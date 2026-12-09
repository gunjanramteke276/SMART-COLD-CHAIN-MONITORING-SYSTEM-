"""Phase 11 tests: device keys, hardware ingest, heartbeat and offline marking."""

from datetime import timedelta

from app.db.base import utcnow
from app.models.sensor import SensorDevice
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


def _issue_key(client, token: str, device_id: str) -> str:
    res = client.post(f"/api/sensors/devices/{device_id}/key", headers=_headers(token))
    assert res.status_code == 201, res.text
    return res.json()["api_key"]


def _post_reading(client, key: str, temp: float, **extra):
    payload = {"temperature_c": temp, "humidity_pct": 50.0, **extra}
    return client.post("/api/device/readings", headers={"X-Device-Key": key}, json=payload)


def test_issue_key_and_ingest_reading(client, seeded):
    officer = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    container_id, device_id = _container_and_device(client, officer, seeded["phc_a"], "ILR-DV-01")

    key = _issue_key(client, officer, device_id)
    assert key.startswith("cck_")
    assert len(key) > 20

    res = _post_reading(client, key, 4.5, battery_pct=88.0, firmware_version="1.0.0")
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["ok"] is True
    assert body["device_code"] == "DEV-ILR-DV-01"
    assert body["reading_id"]
    assert body["alerts_matched"] == 0

    readings = client.get(
        f"/api/sensors/readings?container_id={container_id}", headers=_headers(officer)
    ).json()
    assert len(readings) == 1
    assert readings[0]["is_simulated"] is False
    assert readings[0]["battery_pct"] == 88.0

    devices = client.get("/api/sensors/devices", headers=_headers(officer)).json()
    assert devices[0]["has_api_key"] is True
    assert devices[0]["firmware_version"] == "1.0.0"
    assert devices[0]["is_online"] is True
    assert devices[0]["last_seen_at"] is not None


def test_ingest_rejects_missing_or_wrong_key(client, seeded):
    officer = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    _, device_id = _container_and_device(client, officer, seeded["phc_a"], "ILR-DV-02")
    key = _issue_key(client, officer, device_id)

    missing = client.post("/api/device/readings", json={"temperature_c": 4.0, "humidity_pct": 50.0})
    assert missing.status_code == 401
    assert missing.json()["detail"]["code"] == "DEVICE_KEY_INVALID"

    wrong = _post_reading(client, "cck_" + "0" * 40, 4.0)
    assert wrong.status_code == 401

    # A key from another device does not work either.
    _, other_device = _container_and_device(client, officer, seeded["phc_a"], "ILR-DV-03")
    other_key = _issue_key(client, officer, other_device)
    assert other_key != key
    assert _post_reading(client, other_key, 4.0).status_code == 201


def test_revoked_key_is_rejected(client, seeded):
    officer = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    _, device_id = _container_and_device(client, officer, seeded["phc_a"], "ILR-DV-04")
    key = _issue_key(client, officer, device_id)
    assert _post_reading(client, key, 4.0).status_code == 201

    revoked = client.delete(f"/api/sensors/devices/{device_id}/key", headers=_headers(officer))
    assert revoked.status_code == 200
    assert revoked.json()["has_api_key"] is False

    assert _post_reading(client, key, 4.0).status_code == 401
    again = client.delete(f"/api/sensors/devices/{device_id}/key", headers=_headers(officer))
    assert again.status_code == 409


def test_device_reading_raises_alert(client, seeded):
    officer = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    _, device_id = _container_and_device(client, officer, seeded["phc_a"], "ILR-DV-05")
    key = _issue_key(client, officer, device_id)

    res = _post_reading(client, key, 12.0)
    assert res.status_code == 201, res.text
    assert res.json()["alerts_matched"] >= 1

    alerts = client.get("/api/alerts", headers=_headers(officer)).json()
    assert len(alerts) == 1
    assert alerts[0]["alert_type"] == "TEMPERATURE_HIGH"
    assert alerts[0]["container_code"] == "ILR-DV-05"


def test_heartbeat_updates_last_seen(client, seeded):
    officer = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    _, device_id = _container_and_device(client, officer, seeded["phc_a"], "ILR-DV-06")
    key = _issue_key(client, officer, device_id)

    res = client.post(
        "/api/device/heartbeat",
        headers={"X-Device-Key": key},
        json={"firmware_version": "1.0.1", "battery_pct": 74.0},
    )
    assert res.status_code == 200, res.text
    assert res.json()["ok"] is True

    devices = client.get("/api/sensors/devices", headers=_headers(officer)).json()
    assert devices[0]["firmware_version"] == "1.0.1"
    assert devices[0]["is_online"] is True


def test_nurse_cannot_issue_a_key(client, seeded):
    officer = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    nurse = _sign_in(client, "NR-2001", TEMP_PASSWORD)
    _, device_id = _container_and_device(client, officer, seeded["phc_a"], "ILR-DV-07")

    res = client.post(f"/api/sensors/devices/{device_id}/key", headers=_headers(nurse))
    assert res.status_code == 403


def test_quiet_device_shows_offline(client, seeded, db_session):
    officer = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    _, device_id = _container_and_device(client, officer, seeded["phc_a"], "ILR-DV-08")
    key = _issue_key(client, officer, device_id)
    assert _post_reading(client, key, 4.0).status_code == 201

    device = db_session.get(SensorDevice, device_id)
    assert device is not None
    device.last_seen_at = utcnow() - timedelta(hours=2)
    db_session.commit()

    live = client.get("/api/sensors/live", headers=_headers(officer)).json()
    row = next(item for item in live if item["container_code"] == "ILR-DV-08")
    assert row["is_online"] is False
    assert row["storage_status"] == "OFFLINE"
