"""Phase 10 tests: team user management by a Medical Officer."""

from tests.conftest import NEW_PASSWORD, TEMP_PASSWORD

NEW_TEMP_PASSWORD = "ResetPass#2027"


def _sign_in(client, employee_code: str, password: str) -> tuple[str, str]:
    res = client.post("/api/auth/login", json={"employee_code": employee_code, "password": password})
    assert res.status_code == 200, res.text
    body = res.json()
    if body["must_change_password"]:
        changed = client.post(
            "/api/auth/change-password",
            headers={"Authorization": f"Bearer {body['access_token']}"},
            json={"current_password": password, "new_password": NEW_PASSWORD},
        )
        assert changed.status_code == 200
        return changed.json()["access_token"], changed.json()["refresh_token"]
    return body["access_token"], body["refresh_token"]


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _create_user(client, token: str, code: str, phc_ids: list[str], password: str = TEMP_PASSWORD):
    return client.post(
        "/api/users",
        headers=_headers(token),
        json={
            "employee_code": code,
            "full_name": f"Nurse {code}",
            "email": f"{code.lower()}@example.org",
            "role": "NURSE",
            "phc_ids": phc_ids,
            "temporary_password": password,
        },
    )


def test_officer_lists_and_creates_team_users(client, seeded):
    officer, _ = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    nurse, _ = _sign_in(client, "NR-2001", TEMP_PASSWORD)

    listed = client.get("/api/users", headers=_headers(officer))
    assert listed.status_code == 200
    assert {user["employee_code"] for user in listed.json()} == {"MO-1001", "NR-2001", "NR-2002"}

    created = _create_user(client, officer, "NR-3001", [seeded["phc_a"]])
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["employee_code"] == "NR-3001"
    assert body["must_change_password"] is True
    assert body["phc_ids"] == [seeded["phc_a"]]

    assert "NR-3001" in {user["employee_code"] for user in client.get("/api/users", headers=_headers(officer)).json()}

    # A nurse cannot use the user routes.
    assert client.get("/api/users", headers=_headers(nurse)).status_code == 403
    assert _create_user(client, nurse, "NR-3002", [seeded["phc_a"]]).status_code == 403

    # A PHC outside the officer's assignment is refused, and a code cannot repeat.
    assert _create_user(client, officer, "NR-3003", [seeded["phc_c"]]).status_code == 403
    assert _create_user(client, officer, "NR-3001", [seeded["phc_a"]]).status_code == 409


def test_officer_updates_name_phcs_and_status(client, seeded):
    officer, _ = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    nurse_id = next(
        user["id"]
        for user in client.get("/api/users", headers=_headers(officer)).json()
        if user["employee_code"] == "NR-2001"
    )
    officer_id = next(
        user["id"]
        for user in client.get("/api/users", headers=_headers(officer)).json()
        if user["employee_code"] == "MO-1001"
    )

    updated = client.patch(
        f"/api/users/{nurse_id}",
        headers=_headers(officer),
        json={"full_name": "Rajesh S. Pawar", "phc_ids": [seeded["phc_b"], seeded["phc_a"]]},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["full_name"] == "Rajesh S. Pawar"
    assert set(updated.json()["phc_ids"]) == {seeded["phc_a"], seeded["phc_b"]}

    # The officer cannot give a PHC that is not assigned to them.
    refused = client.patch(
        f"/api/users/{nurse_id}",
        headers=_headers(officer),
        json={"phc_ids": [seeded["phc_c"]]},
    )
    assert refused.status_code == 403

    # The officer cannot lock themselves out.
    assert (
        client.patch(
            f"/api/users/{officer_id}", headers=_headers(officer), json={"is_active": False}
        ).status_code
        == 400
    )
    assert (
        client.patch(
            f"/api/users/{officer_id}", headers=_headers(officer), json={"phc_ids": [seeded["phc_a"]]}
        ).status_code
        == 400
    )

    logs = client.get("/api/audit-logs?entity_type=user", headers=_headers(officer)).json()
    assert any(entry["action"] == "USER_UPDATED" for entry in logs)


def test_password_reset_ends_old_sessions(client, seeded):
    officer, _ = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    _, nurse_refresh = _sign_in(client, "NR-2001", TEMP_PASSWORD)
    nurse_id = next(
        user["id"]
        for user in client.get("/api/users", headers=_headers(officer)).json()
        if user["employee_code"] == "NR-2001"
    )
    officer_id = next(
        user["id"]
        for user in client.get("/api/users", headers=_headers(officer)).json()
        if user["employee_code"] == "MO-1001"
    )

    reset = client.post(
        f"/api/users/{nurse_id}/reset-password",
        headers=_headers(officer),
        json={"temporary_password": NEW_TEMP_PASSWORD},
    )
    assert reset.status_code == 200, reset.text
    assert reset.json()["must_change_password"] is True

    # The open session cannot be refreshed any more.
    stale = client.post("/api/auth/refresh", json={"refresh_token": nurse_refresh})
    assert stale.status_code == 401

    # The new temporary password works and forces a change.
    fresh = client.post(
        "/api/auth/login", json={"employee_code": "NR-2001", "password": NEW_TEMP_PASSWORD}
    )
    assert fresh.status_code == 200
    assert fresh.json()["must_change_password"] is True

    # An officer cannot reset their own password here, and a weak one is refused.
    assert (
        client.post(
            f"/api/users/{officer_id}/reset-password",
            headers=_headers(officer),
            json={"temporary_password": NEW_TEMP_PASSWORD},
        ).status_code
        == 400
    )
    assert (
        client.post(
            f"/api/users/{nurse_id}/reset-password",
            headers=_headers(officer),
            json={"temporary_password": "weak"},
        ).status_code
        == 422
    )


def test_deactivated_user_cannot_sign_in(client, seeded):
    officer, _ = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    nurse_id = next(
        user["id"]
        for user in client.get("/api/users", headers=_headers(officer)).json()
        if user["employee_code"] == "NR-2002"
    )

    off = client.patch(f"/api/users/{nurse_id}", headers=_headers(officer), json={"is_active": False})
    assert off.status_code == 200
    assert off.json()["is_active"] is False

    blocked = client.post("/api/auth/login", json={"employee_code": "NR-2002", "password": TEMP_PASSWORD})
    assert blocked.status_code == 403
    assert blocked.json()["detail"]["code"] == "ACCOUNT_INACTIVE"

    on = client.patch(f"/api/users/{nurse_id}", headers=_headers(officer), json={"is_active": True})
    assert on.status_code == 200

    allowed = client.post("/api/auth/login", json={"employee_code": "NR-2002", "password": TEMP_PASSWORD})
    assert allowed.status_code == 200
