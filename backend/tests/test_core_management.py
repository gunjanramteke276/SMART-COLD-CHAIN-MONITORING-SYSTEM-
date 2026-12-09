"""Phase 2 tests: PHCs, vaccine catalogue, containers, inventory, and Alembic migrations."""

from datetime import date, timedelta

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from app.core.config import get_settings
from tests.conftest import NEW_PASSWORD, TEMP_PASSWORD


def _sign_in(client, employee_code: str, password: str) -> str:
    res = client.post("/api/auth/login", json={"employee_code": employee_code, "password": password})
    assert res.status_code == 200
    body = res.json()
    if body["must_change_password"]:
        changed = client.post(
            "/api/auth/change-password",
            headers={"Authorization": f"Bearer {body['access_token']}"},
            json={"current_password": password, "new_password": NEW_PASSWORD},
        )
        assert changed.status_code == 200
        return changed.json()["access_token"]
    return body["access_token"]


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_alembic_upgrade_and_downgrade(tmp_path, monkeypatch):
    db_file = tmp_path / "alembic_check.db"
    db_url = f"sqlite+pysqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    get_settings.cache_clear()
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url)

    try:
        command.upgrade(cfg, "head")
        engine = create_engine(db_url)
        tables = set(inspect(engine).get_table_names())
        assert {
            "phcs",
            "users",
            "user_phc_assignments",
            "refresh_tokens",
            "vaccine_master",
            "vaccine_storage_requirements",
            "containers",
            "vaccine_batches",
            "container_vaccine_records",
        }.issubset(tables)
        engine.dispose()

        command.downgrade(cfg, "base")
    finally:
        get_settings.cache_clear()


def test_phc_management_and_role_guard(client, seeded):
    officer_token = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    nurse_token = _sign_in(client, "NR-2001", TEMP_PASSWORD)

    # Nurse cannot create or update PHCs.
    res = client.post(
        "/api/phcs",
        headers=_headers(nurse_token),
        json={"code": "PHC-NEW-99", "name": "Blocked PHC", "district": "Pune", "state": "Maharashtra"},
    )
    assert res.status_code == 403

    # Medical Officer can create a PHC and is automatically assigned to it.
    created = client.post(
        "/api/phcs",
        headers=_headers(officer_token),
        json={
            "code": "PHC-SG-04",
            "name": "Sangli PHC",
            "district": "Sangli",
            "state": "Maharashtra",
            "address": "Main Road",
            "contact_phone": "0233-222111",
        },
    )
    assert created.status_code == 201
    phc_id = created.json()["id"]
    assert created.json()["code"] == "PHC-SG-04"

    # Officer can update it.
    updated = client.patch(
        f"/api/phcs/{phc_id}",
        headers=_headers(officer_token),
        json={"name": "Sangli Rural PHC"},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Sangli Rural PHC"


def test_vaccine_master_and_storage_requirements(client, seeded):
    officer_token = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    nurse_token = _sign_in(client, "NR-2001", TEMP_PASSWORD)

    # Nurse cannot create vaccines.
    res = client.post(
        "/api/vaccines",
        headers=_headers(nurse_token),
        json={
            "code": "VAC-TEST",
            "name": "Test Vaccine",
            "category": "Inactivated",
            "doses_per_vial": 10,
            "storage_requirement": {"min_temp_c": 2.0, "max_temp_c": 8.0},
        },
    )
    assert res.status_code == 403

    # Invalid temperature range is rejected.
    bad = client.post(
        "/api/vaccines",
        headers=_headers(officer_token),
        json={
            "code": "VAC-BAD",
            "name": "Bad Range",
            "category": "Inactivated",
            "doses_per_vial": 10,
            "storage_requirement": {"min_temp_c": 10.0, "max_temp_c": 2.0},
        },
    )
    assert bad.status_code == 422

    created = client.post(
        "/api/vaccines",
        headers=_headers(officer_token),
        json={
            "code": "VAC-HEPB",
            "name": "Hepatitis B",
            "category": "Recombinant",
            "manufacturer": "Serum Institute",
            "doses_per_vial": 10,
            "is_freeze_sensitive": True,
            "is_heat_sensitive": True,
            "storage_requirement": {
                "min_temp_c": 2.0,
                "max_temp_c": 8.0,
                "ideal_temp_c": 5.0,
                "min_humidity_pct": 30.0,
                "max_humidity_pct": 65.0,
            },
        },
    )
    assert created.status_code == 201
    vaccine_id = created.json()["id"]

    # Nurse can read the vaccine catalogue.
    listed = client.get("/api/vaccines", headers=_headers(nurse_token))
    assert listed.status_code == 200
    assert any(item["id"] == vaccine_id for item in listed.json())


def test_containers_and_inventory_phc_isolation(client, seeded):
    officer_token = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    nurse_a_token = _sign_in(client, "NR-2001", TEMP_PASSWORD)
    nurse_b_token = _sign_in(client, "NR-2002", TEMP_PASSWORD)

    # Officer creates a vaccine and a container in PHC A.
    vac = client.post(
        "/api/vaccines",
        headers=_headers(officer_token),
        json={
            "code": "VAC-IPV",
            "name": "Inactivated Polio",
            "category": "Inactivated",
            "doses_per_vial": 5,
            "storage_requirement": {"min_temp_c": 2.0, "max_temp_c": 8.0},
        },
    ).json()

    cont_a = client.post(
        "/api/containers",
        headers=_headers(officer_token),
        json={
            "phc_id": seeded["phc_a"],
            "container_code": "ILR-A-01",
            "name": "ILR Unit A",
            "container_type": "ILR",
            "capacity_liters": 120,
        },
    )
    assert cont_a.status_code == 201
    cont_a_id = cont_a.json()["id"]

    # Officer cannot create a container in unassigned PHC C.
    blocked_cont = client.post(
        "/api/containers",
        headers=_headers(officer_token),
        json={
            "phc_id": seeded["phc_c"],
            "container_code": "ILR-C-01",
            "name": "Unassigned",
            "container_type": "ILR",
        },
    )
    assert blocked_cont.status_code == 403

    # Nurse A (PHC A) can see cont_a; Nurse B (PHC B) gets 403.
    assert client.get(f"/api/containers/{cont_a_id}", headers=_headers(nurse_a_token)).status_code == 200
    assert client.get(f"/api/containers/{cont_a_id}", headers=_headers(nurse_b_token)).status_code == 403

    # Nurse A submits an inventory record in PHC A -> status PENDING.
    today = date.today()
    inv_res = client.post(
        "/api/inventory",
        headers=_headers(nurse_a_token),
        json={
            "phc_id": seeded["phc_a"],
            "container_id": cont_a_id,
            "vaccine_id": vac["id"],
            "batch_number": "IPV-2026-10",
            "manufacturing_date": (today - timedelta(days=30)).isoformat(),
            "expiry_date": (today + timedelta(days=365)).isoformat(),
            "received_date": today.isoformat(),
            "quantity_doses": 150,
            "notes": "Received in good condition",
        },
    )
    assert inv_res.status_code == 201
    inv_data = inv_res.json()
    assert inv_data["approval_status"] == "PENDING"
    record_id = inv_data["id"]

    # Nurse A can edit her own pending record.
    patched = client.patch(
        f"/api/inventory/{record_id}",
        headers=_headers(nurse_a_token),
        json={"quantity_doses": 160},
    )
    assert patched.status_code == 200
    assert patched.json()["quantity_doses"] == 160

    # Nurse B cannot access PHC A's inventory record.
    assert client.get(f"/api/inventory/{record_id}", headers=_headers(nurse_b_token)).status_code == 403
    assert client.get("/api/inventory", headers=_headers(nurse_b_token)).json() == []

    # Officer can search and filter PHC A's inventory.
    search_res = client.get("/api/inventory?search=IPV-2026", headers=_headers(officer_token))
    assert search_res.status_code == 200
    assert len(search_res.json()) == 1
