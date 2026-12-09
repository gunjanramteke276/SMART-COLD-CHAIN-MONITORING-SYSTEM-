"""Phase 5 tests: Sensor devices, live monitoring, simulated readings, and history."""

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


def test_sensor_devices_simulation_and_live_monitoring(client, seeded):
    officer_token = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    nurse_a_token = _sign_in(client, "NR-2001", TEMP_PASSWORD)
    nurse_b_token = _sign_in(client, "NR-2002", TEMP_PASSWORD)

    cont_a = client.post(
        "/api/containers",
        headers=_headers(officer_token),
        json={
            "phc_id": seeded["phc_a"],
            "container_code": "ILR-S-01",
            "name": "ILR Sensor Unit",
            "container_type": "ILR",
            "capacity_liters": 120,
        },
    ).json()

    # Nurse cannot register a sensor device.
    assert (
        client.post(
            "/api/sensors/devices",
            headers=_headers(nurse_a_token),
            json={"container_id": cont_a["id"], "device_code": "SIM-S-01"},
        ).status_code
        == 403
    )

    # Officer registers a simulated sensor device.
    dev_res = client.post(
        "/api/sensors/devices",
        headers=_headers(officer_token),
        json={"container_id": cont_a["id"], "device_code": "SIM-S-01", "source_type": "SIMULATED"},
    )
    assert dev_res.status_code == 201
    device_id = dev_res.json()["id"]

    # Simulate 6 hourly readings.
    sim_res = client.post(
        "/api/sensors/simulate?points_per_device=6",
        headers=_headers(officer_token),
    )
    assert sim_res.status_code == 201
    sim_rows = sim_res.json()
    assert len(sim_rows) == 6
    assert all(row["is_simulated"] is True for row in sim_rows)

    # Record a manual/hardware-style reading (is_simulated=False).
    man_res = client.post(
        "/api/sensors/readings",
        headers=_headers(officer_token),
        json={
            "device_id": device_id,
            "temperature_c": 4.5,
            "humidity_pct": 47.0,
            "door_open": False,
            "power_on": True,
            "is_simulated": False,
        },
    )
    assert man_res.status_code == 201
    assert man_res.json()["is_simulated"] is False

    # Live monitoring for Nurse A shows cont_a with NORMAL status and 4.5C.
    live_a = client.get("/api/sensors/live", headers=_headers(nurse_a_token))
    assert live_a.status_code == 200
    assert len(live_a.json()) == 1
    assert live_a.json()[0]["temperature_c"] == 4.5
    assert live_a.json()[0]["storage_status"] == "NORMAL"

    # Nurse B (PHC B) cannot see PHC A's container or readings.
    assert client.get("/api/sensors/live", headers=_headers(nurse_b_token)).json() == []
    assert (
        client.get(
            f"/api/sensors/readings?container_id={cont_a['id']}",
            headers=_headers(nurse_b_token),
        ).status_code
        == 403
    )

    # Officer can fetch hourly readings for cont_a (6 simulated + 1 manual = 7).
    hist = client.get(
        f"/api/sensors/readings?container_id={cont_a['id']}&range=hourly",
        headers=_headers(officer_token),
    )
    assert hist.status_code == 200
    assert len(hist.json()) == 7
