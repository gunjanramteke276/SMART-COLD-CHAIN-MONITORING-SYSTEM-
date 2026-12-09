"""Phase 6 tests: AI/ML temperature forecasting, evaluation metrics, and PHC isolation."""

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


def test_ml_prediction_pipeline_and_isolation(client, seeded):
    officer_token = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    nurse_a_token = _sign_in(client, "NR-2001", TEMP_PASSWORD)
    nurse_b_token = _sign_in(client, "NR-2002", TEMP_PASSWORD)

    cont_a = client.post(
        "/api/containers",
        headers=_headers(officer_token),
        json={
            "phc_id": seeded["phc_a"],
            "container_code": "ILR-ML-01",
            "name": "ILR ML Unit",
            "container_type": "ILR",
            "capacity_liters": 120,
        },
    ).json()

    client.post(
        "/api/sensors/devices",
        headers=_headers(officer_token),
        json={"container_id": cont_a["id"], "device_code": "SIM-ML-01", "source_type": "SIMULATED"},
    )

    # Generate 24 simulated readings so RandomForestRegressor trains & evaluates MAE/RMSE.
    sim = client.post(
        f"/api/sensors/simulate?phc_id={seeded['phc_a']}&points_per_device=24",
        headers=_headers(officer_token),
    )
    assert sim.status_code == 201

    # Nurse cannot trigger prediction run.
    assert client.post("/api/predictions/run", headers=_headers(nurse_a_token)).status_code == 403

    # Officer runs predictions.
    run_res = client.post(
        f"/api/predictions/run?container_id={cont_a['id']}&horizon_minutes=60",
        headers=_headers(officer_token),
    )
    assert run_res.status_code == 201
    preds = run_res.json()
    assert len(preds) == 1
    p = preds[0]
    assert p["model_name"] == "RandomForestRegressor"
    assert p["sample_count"] == 24
    assert p["mae"] is not None and p["mae"] >= 0.0
    assert p["rmse"] is not None and p["rmse"] >= 0.0
    assert p["confidence_low_c"] <= p["predicted_temp_c"] <= p["confidence_high_c"]
    assert p["is_simulated_data"] is True

    # Nurse A (PHC A) can view predictions; Nurse B (PHC B) sees empty list and 403 on cont_a.
    assert len(client.get("/api/predictions", headers=_headers(nurse_a_token)).json()) == 1
    assert client.get("/api/predictions", headers=_headers(nurse_b_token)).json() == []
    assert (
        client.get(
            f"/api/predictions?container_id={cont_a['id']}",
            headers=_headers(nurse_b_token),
        ).status_code
        == 403
    )
