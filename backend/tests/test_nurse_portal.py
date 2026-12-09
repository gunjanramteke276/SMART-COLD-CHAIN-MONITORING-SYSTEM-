"""Phase 3 tests: Nurse Portal workflow, summary counts, and pending-only edits."""

from datetime import date, timedelta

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


def test_nurse_summary_mine_filter_and_pending_edit(client, seeded):
    officer_token = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    nurse_a_token = _sign_in(client, "NR-2001", TEMP_PASSWORD)

    vac = client.post(
        "/api/vaccines",
        headers=_headers(officer_token),
        json={
            "code": "VAC-MR-N",
            "name": "Measles-Rubella",
            "category": "Live Attenuated",
            "doses_per_vial": 5,
            "storage_requirement": {"min_temp_c": 2.0, "max_temp_c": 8.0},
        },
    ).json()

    cont = client.post(
        "/api/containers",
        headers=_headers(officer_token),
        json={
            "phc_id": seeded["phc_a"],
            "container_code": "ILR-N-01",
            "name": "ILR Unit 1",
            "container_type": "ILR",
            "capacity_liters": 120,
        },
    ).json()

    today = date.today()

    # Officer creates an APPROVED record in PHC A.
    approved_res = client.post(
        "/api/inventory",
        headers=_headers(officer_token),
        json={
            "phc_id": seeded["phc_a"],
            "container_id": cont["id"],
            "vaccine_id": vac["id"],
            "batch_number": "MR-OFF-01",
            "expiry_date": (today + timedelta(days=200)).isoformat(),
            "received_date": today.isoformat(),
            "quantity_doses": 100,
        },
    )
    assert approved_res.status_code == 201
    approved_id = approved_res.json()["id"]

    # Nurse A submits a PENDING record in PHC A.
    pending_res = client.post(
        "/api/inventory",
        headers=_headers(nurse_a_token),
        json={
            "phc_id": seeded["phc_a"],
            "container_id": cont["id"],
            "vaccine_id": vac["id"],
            "batch_number": "MR-NRS-02",
            "expiry_date": (today + timedelta(days=250)).isoformat(),
            "received_date": today.isoformat(),
            "quantity_doses": 75,
            "notes": "Cold box verified",
        },
    )
    assert pending_res.status_code == 201
    pending_id = pending_res.json()["id"]
    assert pending_res.json()["approval_status"] == "PENDING"

    # Nurse summary only counts her own submissions.
    summary = client.get("/api/inventory/summary", headers=_headers(nurse_a_token))
    assert summary.status_code == 200
    s = summary.json()
    assert s["total_records"] == 1
    assert s["pending_count"] == 1
    assert s["approved_count"] == 0

    # Nurse ?mine=true returns only her entry, not the officer's entry.
    mine = client.get("/api/inventory?mine=true", headers=_headers(nurse_a_token)).json()
    assert len(mine) == 1
    assert mine[0]["id"] == pending_id

    # Nurse can edit her pending entry.
    edited = client.patch(
        f"/api/inventory/{pending_id}",
        headers=_headers(nurse_a_token),
        json={"quantity_doses": 80, "notes": "Updated count"},
    )
    assert edited.status_code == 200
    assert edited.json()["quantity_doses"] == 80
    assert edited.json()["notes"] == "Updated count"

    # Nurse cannot edit an officer's approved entry.
    blocked = client.patch(
        f"/api/inventory/{approved_id}",
        headers=_headers(nurse_a_token),
        json={"quantity_doses": 999},
    )
    assert blocked.status_code == 403
