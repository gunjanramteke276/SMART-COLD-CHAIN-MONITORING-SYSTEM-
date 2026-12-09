"""Phase 7 tests: alert rules, acknowledgement, risk scores and precautionary actions."""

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


def _container_and_device(client, token: str, phc_id: str, code: str) -> tuple[str, str]:
    container = client.post(
        "/api/containers",
        headers=_headers(token),
        json={
            "phc_id": phc_id,
            "container_code": code,
            "name": f"ILR {code}",
            "container_type": "ILR",
            "capacity_liters": 100,
        },
    )
    assert container.status_code == 201, container.text
    container_id = container.json()["id"]

    device = client.post(
        "/api/sensors/devices",
        headers=_headers(token),
        json={"container_id": container_id, "device_code": f"DEV-{code}", "source_type": "HARDWARE"},
    )
    assert device.status_code == 201, device.text
    return container_id, device.json()["id"]


def _post_reading(client, token: str, device_id: str, temp: float, **extra):
    payload = {"device_id": device_id, "temperature_c": temp, "humidity_pct": 50.0, **extra}
    return client.post("/api/sensors/readings", headers=_headers(token), json=payload)


def test_high_temperature_opens_one_alert_with_actions(client, seeded):
    officer = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    _, device_id = _container_and_device(client, officer, seeded["phc_a"], "ILR-AL-01")

    assert _post_reading(client, officer, device_id, 4.5).status_code == 201
    normal = client.get("/api/alerts", headers=_headers(officer)).json()
    assert normal == []

    hot = _post_reading(client, officer, device_id, 11.2)
    assert hot.status_code == 201

    alerts = client.get("/api/alerts", headers=_headers(officer)).json()
    assert len(alerts) == 1
    alert = alerts[0]
    assert alert["alert_type"] == "TEMPERATURE_HIGH"
    assert alert["severity"] == "CRITICAL"
    assert alert["status"] == "OPEN"
    assert len(alert["actions"]) == 5
    assert alert["actions"][0]["is_done"] is False

    # A second hot reading does not open a duplicate alert.
    assert _post_reading(client, officer, device_id, 12.0).status_code == 201
    again = client.get("/api/alerts", headers=_headers(officer)).json()
    assert len(again) == 1


def test_nurse_acknowledges_and_completes_action(client, seeded):
    officer = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    nurse_a = _sign_in(client, "NR-2001", TEMP_PASSWORD)
    nurse_b = _sign_in(client, "NR-2002", TEMP_PASSWORD)
    _, device_id = _container_and_device(client, officer, seeded["phc_a"], "ILR-AL-02")

    assert _post_reading(client, officer, device_id, 9.0, door_open=True).status_code == 201
    alerts = client.get("/api/alerts", headers=_headers(nurse_a)).json()
    types = {a["alert_type"] for a in alerts}
    assert "TEMPERATURE_HIGH" in types
    assert "DOOR_OPEN" in types

    door_alert = next(a for a in alerts if a["alert_type"] == "DOOR_OPEN")
    temp_alert = next(a for a in alerts if a["alert_type"] == "TEMPERATURE_HIGH")

    # Nurse from another PHC cannot see or acknowledge this alert.
    assert client.post(f"/api/alerts/{door_alert['id']}/acknowledge", headers=_headers(nurse_b)).status_code == 403
    assert client.get("/api/alerts", headers=_headers(nurse_b)).json() == []

    acked = client.post(f"/api/alerts/{door_alert['id']}/acknowledge", headers=_headers(nurse_a))
    assert acked.status_code == 200
    assert acked.json()["status"] == "ACKNOWLEDGED"
    assert acked.json()["acknowledged_by_name"] == "Rajesh Pawar"

    # The same alert cannot be acknowledged twice.
    assert client.post(f"/api/alerts/{door_alert['id']}/acknowledge", headers=_headers(nurse_a)).status_code == 409

    action = temp_alert["actions"][0]
    done = client.post(f"/api/actions/{action['id']}/complete", headers=_headers(nurse_a))
    assert done.status_code == 200
    assert done.json()["is_done"] is True
    assert done.json()["done_by_name"] == "Rajesh Pawar"

    actions = client.get(f"/api/alerts/{temp_alert['id']}/actions", headers=_headers(nurse_a)).json()
    assert [a["action_code"] for a in actions] == [
        "CHECK_DOOR",
        "CHECK_POWER",
        "NOTIFY_OFFICER",
        "MOVE_STOCK",
        "RECORD_ACTION",
    ]


def test_risk_assessment_and_offline_sensor(client, seeded, db_session):
    from datetime import timedelta

    from app.db.base import utcnow
    from app.models.sensor import SensorDevice

    officer = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    container_id, device_id = _container_and_device(client, officer, seeded["phc_a"], "ILR-AL-03")

    assert _post_reading(client, officer, device_id, 15.0, power_on=False).status_code == 201

    evaluated = client.post("/api/alerts/evaluate", headers=_headers(officer))
    assert evaluated.status_code == 200
    rows = evaluated.json()
    assert len(rows) == 1
    assert rows[0]["container_id"] == container_id
    assert rows[0]["score"] >= 45
    assert rows[0]["level"] in ("HIGH", "CRITICAL")
    assert rows[0]["reasons"]

    # Nurses cannot run the evaluation; they can read the latest risk.
    assert client.post("/api/alerts/evaluate", headers=_headers(_sign_in(client, "NR-2001", TEMP_PASSWORD))).status_code == 403
    risk = client.get(f"/api/risk/{container_id}", headers=_headers(officer))
    assert risk.status_code == 200
    assert risk.json()["score"] == rows[0]["score"]
    assert len(client.get("/api/risk", headers=_headers(officer)).json()) == 1

    # Sensor silence for more than 30 minutes opens a SENSOR_OFFLINE alert.
    device = db_session.get(SensorDevice, device_id)
    device.last_seen_at = utcnow() - timedelta(hours=2)
    db_session.commit()

    client.post("/api/alerts/evaluate", headers=_headers(officer))
    alerts = client.get("/api/alerts", headers=_headers(officer)).json()
    assert "SENSOR_OFFLINE" in {a["alert_type"] for a in alerts}


def test_normal_reading_keeps_risk_low(client, seeded):
    officer = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    container_id, device_id = _container_and_device(client, officer, seeded["phc_a"], "ILR-AL-04")

    assert _post_reading(client, officer, device_id, 5.0).status_code == 201
    rows = client.post("/api/alerts/evaluate", headers=_headers(officer)).json()
    assert len(rows) == 1
    assert rows[0]["level"] == "LOW"
    assert client.get("/api/alerts", headers=_headers(officer)).json() == []
