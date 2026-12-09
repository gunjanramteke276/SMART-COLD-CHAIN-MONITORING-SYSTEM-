"""Phase 1 checks: login, forced password change, roles and PHC isolation."""

from tests.conftest import NEW_PASSWORD, TEMP_PASSWORD


def login(client, code: str, password: str = TEMP_PASSWORD):
    return client.post("/api/auth/login", json={"employee_code": code, "password": password})


def auth_header(payload: dict) -> dict:
    return {"Authorization": f"Bearer {payload['access_token']}"}


def sign_in_ready(client, code: str) -> dict:
    """Sign in and change the temporary password when the server asks for it."""
    body = login(client, code).json()
    if body["must_change_password"]:
        response = client.post(
            "/api/auth/change-password",
            headers=auth_header(body),
            json={"current_password": TEMP_PASSWORD, "new_password": NEW_PASSWORD},
        )
        assert response.status_code == 200
        return response.json()
    return body


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["database"] == "ok"


def test_login_returns_tokens_and_flag(client, seeded):
    response = login(client, "mo-1001")
    assert response.status_code == 200
    body = response.json()
    assert body["must_change_password"] is True
    assert body["user"]["role"] == "MEDICAL_OFFICER"
    assert len(body["user"]["phc_ids"]) == 2
    assert body["access_token"]
    assert body["refresh_token"]


def test_login_with_wrong_password_fails(client, seeded):
    response = login(client, "MO-1001", "WrongPass#2026")
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "INVALID_CREDENTIALS"


def test_login_with_unknown_code_fails_with_same_message(client, seeded):
    response = login(client, "MO-9999")
    assert response.status_code == 401
    assert response.json()["detail"]["message"] == "Employee code or password is not correct."


def test_work_is_blocked_until_password_changes(client, seeded):
    body = login(client, "MO-1001").json()
    response = client.get("/api/phcs", headers=auth_header(body))
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "PASSWORD_CHANGE_REQUIRED"


def test_weak_password_is_rejected(client, seeded):
    body = login(client, "MO-1001").json()
    response = client.post(
        "/api/auth/change-password",
        headers=auth_header(body),
        json={"current_password": TEMP_PASSWORD, "new_password": "short"},
    )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "WEAK_PASSWORD"


def test_wrong_current_password_is_rejected(client, seeded):
    body = login(client, "MO-1001").json()
    response = client.post(
        "/api/auth/change-password",
        headers=auth_header(body),
        json={"current_password": "NotThePass#2026", "new_password": NEW_PASSWORD},
    )
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "INVALID_CURRENT_PASSWORD"


def test_password_change_grants_access_and_revokes_old_sessions(client, seeded):
    body = login(client, "MO-1001").json()
    response = client.post(
        "/api/auth/change-password",
        headers=auth_header(body),
        json={"current_password": TEMP_PASSWORD, "new_password": NEW_PASSWORD},
    )
    assert response.status_code == 200
    new_body = response.json()
    assert new_body["must_change_password"] is False

    phcs = client.get("/api/phcs", headers=auth_header(new_body))
    assert phcs.status_code == 200
    assert sorted(item["code"] for item in phcs.json()) == ["PHC-ND-01", "PHC-WR-02"]

    # The refresh token from before the change must be dead.
    reused = client.post("/api/auth/refresh", json={"refresh_token": body["refresh_token"]})
    assert reused.status_code == 401


def test_nurse_cannot_use_medical_officer_routes(client, seeded):
    body = login(client, "NR-2001").json()
    response = client.get("/api/users", headers=auth_header(body))
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "FORBIDDEN"


def test_nurse_sees_only_assigned_phc(client, seeded):
    body = login(client, "NR-2001").json()
    phcs = client.get("/api/phcs", headers=auth_header(body))
    assert phcs.status_code == 200
    assert [item["code"] for item in phcs.json()] == ["PHC-ND-01"]

    own = client.get(f"/api/phcs/{seeded['phc_a']}", headers=auth_header(body))
    assert own.status_code == 200

    other = client.get(f"/api/phcs/{seeded['phc_b']}", headers=auth_header(body))
    assert other.status_code == 403
    assert other.json()["detail"]["code"] == "PHC_FORBIDDEN"


def test_officer_lists_only_users_from_shared_phcs(client, seeded):
    body = sign_in_ready(client, "MO-1001")
    response = client.get("/api/users", headers=auth_header(body))
    assert response.status_code == 200
    codes = sorted(user["employee_code"] for user in response.json())
    assert codes == ["MO-1001", "NR-2001", "NR-2002"]


def test_officer_creates_nurse_with_temporary_password(client, seeded):
    body = sign_in_ready(client, "MO-1001")
    response = client.post(
        "/api/users",
        headers=auth_header(body),
        json={
            "employee_code": "NR-2003",
            "full_name": "Asha More",
            "email": "asha.more@example.org",
            "role": "NURSE",
            "phc_ids": [seeded["phc_a"]],
            "temporary_password": TEMP_PASSWORD,
        },
    )
    assert response.status_code == 201
    created = response.json()
    assert created["must_change_password"] is True
    assert created["phc_ids"] == [seeded["phc_a"]]

    new_login = login(client, "NR-2003")
    assert new_login.status_code == 200
    blocked = client.get("/api/phcs", headers=auth_header(new_login.json()))
    assert blocked.status_code == 403
    assert blocked.json()["detail"]["code"] == "PASSWORD_CHANGE_REQUIRED"


def test_officer_cannot_assign_unassigned_phc(client, seeded):
    body = sign_in_ready(client, "MO-1001")
    response = client.post(
        "/api/users",
        headers=auth_header(body),
        json={
            "employee_code": "NR-2004",
            "full_name": "Vikas Jadhav",
            "role": "NURSE",
            "phc_ids": [seeded["phc_c"]],
            "temporary_password": TEMP_PASSWORD,
        },
    )
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "PHC_FORBIDDEN"


def test_duplicate_employee_code_is_rejected(client, seeded):
    body = sign_in_ready(client, "MO-1001")
    payload = {
        "employee_code": "nr-2001",
        "full_name": "Copy User",
        "role": "NURSE",
        "phc_ids": [seeded["phc_a"]],
        "temporary_password": TEMP_PASSWORD,
    }
    response = client.post("/api/users", headers=auth_header(body), json=payload)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "EMPLOYEE_CODE_TAKEN"


def test_refresh_token_rotation_and_reuse_detection(client, seeded):
    body = login(client, "NR-2001").json()
    first = client.post("/api/auth/refresh", json={"refresh_token": body["refresh_token"]})
    assert first.status_code == 200
    rotated = first.json()

    reuse = client.post("/api/auth/refresh", json={"refresh_token": body["refresh_token"]})
    assert reuse.status_code == 401
    assert reuse.json()["detail"]["code"] == "INVALID_REFRESH_TOKEN"

    # Reuse detection ends every session, including the rotated token.
    after = client.post("/api/auth/refresh", json={"refresh_token": rotated["refresh_token"]})
    assert after.status_code == 401


def test_logout_revokes_refresh_token(client, seeded):
    body = login(client, "NR-2001").json()
    logout = client.post("/api/auth/logout", json={"refresh_token": body["refresh_token"]})
    assert logout.status_code == 204
    reuse = client.post("/api/auth/refresh", json={"refresh_token": body["refresh_token"]})
    assert reuse.status_code == 401


def test_invalid_access_token_is_rejected(client, seeded):
    response = client.get("/api/phcs", headers={"Authorization": "Bearer not-a-token"})
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "INVALID_TOKEN"
