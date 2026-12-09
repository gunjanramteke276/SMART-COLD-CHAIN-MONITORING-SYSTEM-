"""Phase 4 tests: Medical Officer approvals, rejections, officer edits, and audit logs."""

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


def test_officer_approval_rejection_and_audit_trail(client, seeded):
    officer_token = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    nurse_a_token = _sign_in(client, "NR-2001", TEMP_PASSWORD)

    vac = client.post(
        "/api/vaccines",
        headers=_headers(officer_token),
        json={
            "code": "VAC-ROTA",
            "name": "Rotavirus",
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
            "container_code": "ILR-MO-01",
            "name": "ILR Unit MO",
            "container_type": "ILR",
            "capacity_liters": 120,
        },
    ).json()

    today = date.today()
    rec1 = client.post(
        "/api/inventory",
        headers=_headers(nurse_a_token),
        json={
            "phc_id": seeded["phc_a"],
            "container_id": cont["id"],
            "vaccine_id": vac["id"],
            "batch_number": "ROTA-01",
            "expiry_date": (today + timedelta(days=180)).isoformat(),
            "received_date": today.isoformat(),
            "quantity_doses": 120,
        },
    ).json()

    rec2 = client.post(
        "/api/inventory",
        headers=_headers(nurse_a_token),
        json={
            "phc_id": seeded["phc_a"],
            "container_id": cont["id"],
            "vaccine_id": vac["id"],
            "batch_number": "ROTA-02",
            "expiry_date": (today + timedelta(days=180)).isoformat(),
            "received_date": today.isoformat(),
            "quantity_doses": 50,
        },
    ).json()

    # Nurse cannot approve or reject entries, or view audit logs.
    assert client.post(f"/api/inventory/{rec1['id']}/approve", headers=_headers(nurse_a_token)).status_code == 403
    assert (
        client.post(
            f"/api/inventory/{rec1['id']}/reject",
            headers=_headers(nurse_a_token),
            json={"reason": "Invalid"},
        ).status_code
        == 403
    )
    assert client.get("/api/audit-logs", headers=_headers(nurse_a_token)).status_code == 403

    # Officer edits rec1 before approving.
    edited = client.patch(
        f"/api/inventory/{rec1['id']}",
        headers=_headers(officer_token),
        json={"quantity_doses": 115, "reason": "5 doses damaged in transit"},
    )
    assert edited.status_code == 200
    assert edited.json()["quantity_doses"] == 115

    # Officer approves rec1.
    approved = client.post(
        f"/api/inventory/{rec1['id']}/approve",
        headers=_headers(officer_token),
        json={"reason": "Verified physical count"},
    )
    assert approved.status_code == 200
    assert approved.json()["approval_status"] == "APPROVED"

    # Officer rejects rec2 (reason is required).
    bad_reject = client.post(
        f"/api/inventory/{rec2['id']}/reject",
        headers=_headers(officer_token),
        json={"reason": "No"},
    )
    assert bad_reject.status_code == 422

    rejected = client.post(
        f"/api/inventory/{rec2['id']}/reject",
        headers=_headers(officer_token),
        json={"reason": "Batch label unreadable"},
    )
    assert rejected.status_code == 200
    assert rejected.json()["approval_status"] == "REJECTED"
    assert rejected.json()["rejection_reason"] == "Batch label unreadable"

    # Audit logs contain edit, approve, and reject entries.
    logs = client.get("/api/audit-logs", headers=_headers(officer_token))
    assert logs.status_code == 200
    actions = [entry["action"] for entry in logs.json()]
    assert "INVENTORY_EDITED" in actions
    assert "INVENTORY_APPROVED" in actions
    assert "INVENTORY_REJECTED" in actions
