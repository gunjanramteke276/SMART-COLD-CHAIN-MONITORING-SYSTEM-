"""Phase 9 tests: alert notifications, escalation, read state and the daily digest."""

from datetime import timedelta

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


def test_new_alert_notifies_nurses_in_the_phc(client, seeded):
    officer = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    nurse_a = _sign_in(client, "NR-2001", TEMP_PASSWORD)
    nurse_b = _sign_in(client, "NR-2002", TEMP_PASSWORD)

    _, device_id = _container_and_device(client, officer, seeded["phc_a"], "ILR-NT-01")
    assert _post_reading(client, officer, device_id, 11.2).status_code == 201

    inbox = client.get("/api/notifications", headers=_headers(nurse_a))
    assert inbox.status_code == 200
    items = inbox.json()
    assert len(items) == 1
    assert items[0]["kind"] == "ALERT_OPENED"
    assert items[0]["title"] == "New alert: Temperature high"
    assert "11.2" in items[0]["body"]
    assert items[0]["phc_code"] == "PHC-ND-01"
    assert items[0]["is_read"] is False

    # A nurse in another PHC and the officer get no "opened" message.
    assert client.get("/api/notifications", headers=_headers(nurse_b)).json() == []
    assert client.get("/api/notifications", headers=_headers(officer)).json() == []

    # A second hot reading does not repeat the message.
    assert _post_reading(client, officer, device_id, 12.0).status_code == 201
    assert len(client.get("/api/notifications", headers=_headers(nurse_a)).json()) == 1


def test_escalation_reminds_nurse_then_officer(client, seeded, db_session):
    from app.db.base import utcnow
    from app.models.alert import Alert

    officer = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    nurse_a = _sign_in(client, "NR-2001", TEMP_PASSWORD)

    _, device_id = _container_and_device(client, officer, seeded["phc_a"], "ILR-NT-02")
    assert _post_reading(client, officer, device_id, 11.0).status_code == 201

    alert = db_session.query(Alert).one()
    alert.opened_at = utcnow() - timedelta(minutes=45)
    db_session.commit()

    first = client.post("/api/notifications/escalate", headers=_headers(officer))
    assert first.status_code == 200
    assert [item["kind"] for item in first.json()] == ["ALERT_REMINDER"]

    nurse_inbox = client.get("/api/notifications", headers=_headers(nurse_a)).json()
    assert {item["kind"] for item in nurse_inbox} == {"ALERT_OPENED", "ALERT_REMINDER"}
    reminder = next(item for item in nurse_inbox if item["kind"] == "ALERT_REMINDER")
    assert "45 minutes" in reminder["body"]
    assert client.get("/api/notifications", headers=_headers(officer)).json() == []

    # After one hour the Medical Officer is told.
    alert.opened_at = utcnow() - timedelta(minutes=90)
    db_session.commit()

    second = client.post("/api/notifications/escalate", headers=_headers(officer))
    assert second.status_code == 200
    assert [item["kind"] for item in second.json()] == ["ALERT_ESCALATION"]

    officer_inbox = client.get("/api/notifications", headers=_headers(officer)).json()
    assert len(officer_inbox) == 1
    assert officer_inbox[0]["title"] == "Escalation: Temperature high not acknowledged"

    # A repeat run creates nothing new.
    third = client.post("/api/notifications/escalate", headers=_headers(officer))
    assert third.json() == []
    assert len(client.get("/api/notifications", headers=_headers(nurse_a)).json()) == 2

    # Nurses cannot run the escalation check.
    assert client.post("/api/notifications/escalate", headers=_headers(nurse_a)).status_code == 403


def test_read_state_and_ownership(client, seeded):
    officer = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    nurse_a = _sign_in(client, "NR-2001", TEMP_PASSWORD)
    nurse_b = _sign_in(client, "NR-2002", TEMP_PASSWORD)

    _, device_id = _container_and_device(client, officer, seeded["phc_a"], "ILR-NT-03")
    assert _post_reading(client, officer, device_id, 9.0, door_open=True).status_code == 201

    items = client.get("/api/notifications", headers=_headers(nurse_a)).json()
    assert len(items) == 2  # high temperature and door open

    assert client.get("/api/notifications/unread-count", headers=_headers(nurse_a)).json() == {"count": 2}

    # Another user cannot read or change this notification.
    assert (
        client.post(f"/api/notifications/{items[0]['id']}/read", headers=_headers(nurse_b)).status_code
        == 404
    )

    read = client.post(f"/api/notifications/{items[0]['id']}/read", headers=_headers(nurse_a))
    assert read.status_code == 200
    assert read.json()["is_read"] is True
    assert read.json()["read_at"] is not None

    unread = client.get("/api/notifications?unread_only=true", headers=_headers(nurse_a)).json()
    assert len(unread) == 1

    cleared = client.post("/api/notifications/read-all", headers=_headers(nurse_a))
    assert cleared.status_code == 200
    assert cleared.json() == {"count": 0}
    assert client.get("/api/notifications/unread-count", headers=_headers(nurse_a)).json() == {"count": 0}


def test_acknowledged_alert_is_not_escalated(client, seeded, db_session):
    from app.db.base import utcnow
    from app.models.alert import Alert

    officer = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    nurse_a = _sign_in(client, "NR-2001", TEMP_PASSWORD)

    _, device_id = _container_and_device(client, officer, seeded["phc_a"], "ILR-NT-05")
    assert _post_reading(client, officer, device_id, 11.0).status_code == 201

    alert = db_session.query(Alert).one()
    alert.opened_at = utcnow() - timedelta(minutes=120)
    db_session.commit()

    acked = client.post(f"/api/alerts/{alert.id}/acknowledge", headers=_headers(nurse_a))
    assert acked.status_code == 200

    created = client.post("/api/notifications/escalate", headers=_headers(officer))
    assert created.status_code == 200
    assert created.json() == []
    assert client.get("/api/notifications", headers=_headers(officer)).json() == []


def test_escalation_follows_the_phc_of_the_alert(client, seeded, db_session):
    from app.db.base import utcnow
    from app.models.alert import Alert

    officer = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    nurse_a = _sign_in(client, "NR-2001", TEMP_PASSWORD)
    nurse_b = _sign_in(client, "NR-2002", TEMP_PASSWORD)

    _, device_id = _container_and_device(client, officer, seeded["phc_b"], "ILR-NT-06")
    assert _post_reading(client, officer, device_id, 11.0).status_code == 201

    # Only the nurse of that PHC gets the opened message.
    assert client.get("/api/notifications", headers=_headers(nurse_a)).json() == []
    assert len(client.get("/api/notifications", headers=_headers(nurse_b)).json()) == 1

    alert = db_session.query(Alert).one()
    alert.opened_at = utcnow() - timedelta(minutes=75)
    db_session.commit()

    client.post("/api/notifications/escalate", headers=_headers(officer))
    assert len(client.get("/api/notifications", headers=_headers(nurse_b)).json()) == 2
    assert client.get("/api/notifications", headers=_headers(nurse_a)).json() == []
    assert len(client.get("/api/notifications", headers=_headers(officer)).json()) == 1


def test_sensor_offline_alert_notifies_the_nurse(client, seeded, db_session):
    from app.db.base import utcnow
    from app.models.sensor import SensorDevice

    officer = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    nurse_a = _sign_in(client, "NR-2001", TEMP_PASSWORD)

    _, device_id = _container_and_device(client, officer, seeded["phc_a"], "ILR-NT-07")
    device = db_session.get(SensorDevice, device_id)
    device.last_seen_at = utcnow() - timedelta(hours=2)
    db_session.commit()

    assert client.post("/api/alerts/evaluate", headers=_headers(officer)).status_code == 200

    items = client.get("/api/notifications", headers=_headers(nurse_a)).json()
    assert [item["kind"] for item in items] == ["ALERT_OPENED"]
    assert items[0]["title"] == "New alert: Sensor offline"


def test_daily_digest_is_sent_once_per_day(client, seeded):
    officer = _sign_in(client, "MO-1001", TEMP_PASSWORD)

    _, device_id = _container_and_device(client, officer, seeded["phc_a"], "ILR-NT-04")
    assert _post_reading(client, officer, device_id, 11.5).status_code == 201

    preview = client.get("/api/notifications/digest", headers=_headers(officer))
    assert preview.status_code == 200
    body = preview.json()
    assert body["open_alerts"] == 1
    assert body["critical_alerts"] == 1
    assert body["high_risk_containers"] == 0
    assert "Open alerts: 1" in body["summary"]

    sent = client.post("/api/notifications/digest", headers=_headers(officer))
    assert sent.status_code == 200
    assert sent.json()["kind"] == "DAILY_DIGEST"
    assert sent.json()["title"].startswith("Daily digest for ")

    again = client.post("/api/notifications/digest", headers=_headers(officer))
    assert again.status_code == 409

    inbox = client.get("/api/notifications", headers=_headers(officer)).json()
    assert [item["kind"] for item in inbox] == ["DAILY_DIGEST"]


def test_digest_counts_batches_that_expire_soon(client, seeded):
    from datetime import date, timedelta as td

    officer = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    container_id, _ = _container_and_device(client, officer, seeded["phc_a"], "ILR-NT-08")

    vaccine = client.post(
        "/api/vaccines",
        headers=_headers(officer),
        json={
            "code": "VAC-NT-01",
            "name": "Vaccine NT",
            "category": "Routine",
            "doses_per_vial": 10,
            "is_freeze_sensitive": True,
            "is_heat_sensitive": True,
            "storage_requirement": {"min_temp_c": 2.0, "max_temp_c": 8.0},
        },
    )
    assert vaccine.status_code == 201, vaccine.text

    soon = (date.today() + td(days=10)).isoformat()
    record = client.post(
        "/api/inventory",
        headers=_headers(officer),
        json={
            "phc_id": seeded["phc_a"],
            "container_id": container_id,
            "vaccine_id": vaccine.json()["id"],
            "batch_number": "BATCH-SOON",
            "expiry_date": soon,
            "received_date": date.today().isoformat(),
            "quantity_doses": 40,
        },
    )
    assert record.status_code == 201, record.text

    digest = client.get("/api/notifications/digest", headers=_headers(officer)).json()
    assert digest["expiring_batches"] == 1
    assert "Batches expiring within 30 days: 1" in digest["summary"]
