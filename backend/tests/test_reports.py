"""Phase 8 tests: report preview, CSV and PDF export, audit logging and PHC scope."""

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


def _container_with_reading(client, token: str, phc_id: str, code: str, temp: float) -> str:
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

    reading = client.post(
        "/api/sensors/readings",
        headers=_headers(token),
        json={"device_id": device.json()["id"], "temperature_c": temp, "humidity_pct": 50.0},
    )
    assert reading.status_code == 201, reading.text
    return container_id


def test_report_types_and_preview(client, seeded):
    officer = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    _container_with_reading(client, officer, seeded["phc_a"], "ILR-RP-01", 4.5)
    _container_with_reading(client, officer, seeded["phc_a"], "ILR-RP-02", 12.0)

    types = client.get("/api/reports", headers=_headers(officer))
    assert types.status_code == 200
    keys = [item["key"] for item in types.json()]
    assert keys == ["TEMPERATURE_COMPLIANCE", "INVENTORY_STOCK", "ALERT_SUMMARY", "AUDIT_TRAIL"]

    preview = client.get("/api/reports/TEMPERATURE_COMPLIANCE", headers=_headers(officer))
    assert preview.status_code == 200
    body = preview.json()
    assert body["row_count"] == 2
    assert body["columns"][0] == "PHC"
    assert body["summary"][0] == {"label": "Containers", "value": "2"}
    assert body["filters"][0].startswith("Period: ")

    codes = {row[1] for row in body["rows"]}
    assert codes == {"ILR-RP-01", "ILR-RP-02"}

    # The hot container has one excursion and less than full compliance.
    hot = next(row for row in body["rows"] if row[1] == "ILR-RP-02")
    assert hot[9] == "1"
    assert hot[10] == "0.0"

    assert client.get("/api/reports/NOT_A_REPORT", headers=_headers(officer)).status_code == 404


def test_csv_export_writes_audit_log(client, seeded):
    officer = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    _container_with_reading(client, officer, seeded["phc_a"], "ILR-RP-03", 5.0)

    res = client.get(
        "/api/reports/TEMPERATURE_COMPLIANCE/export?format=csv",
        headers=_headers(officer),
    )
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/csv")
    assert "attachment; filename=" in res.headers["content-disposition"]
    assert ".csv" in res.headers["content-disposition"]

    text = res.content.decode("utf-8")
    lines = text.strip().splitlines()
    assert lines[0].startswith("PHC,Container,Name,Type,Readings")
    assert "ILR-RP-03" in text

    logs = client.get("/api/audit-logs?entity_type=report", headers=_headers(officer))
    assert logs.status_code == 200
    entries = logs.json()
    assert len(entries) == 2  # one entry per assigned PHC
    assert {entry["action"] for entry in entries} == {"EXPORT_REPORT"}
    assert {entry["entity_id"] for entry in entries} == {"TEMPERATURE_COMPLIANCE"}


def test_pdf_export_returns_pdf(client, seeded):
    officer = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    _container_with_reading(client, officer, seeded["phc_a"], "ILR-RP-04", 4.0)

    res = client.get("/api/reports/ALERT_SUMMARY/export?format=pdf", headers=_headers(officer))
    assert res.status_code == 200
    assert res.headers["content-type"] == "application/pdf"
    assert res.content.startswith(b"%PDF")
    assert len(res.content) > 1000

    bad = client.get("/api/reports/ALERT_SUMMARY/export?format=xlsx", headers=_headers(officer))
    assert bad.status_code == 422


def _vaccine(client, token: str, code: str) -> str:
    res = client.post(
        "/api/vaccines",
        headers=_headers(token),
        json={
            "code": code,
            "name": f"Vaccine {code}",
            "category": "Routine",
            "doses_per_vial": 10,
            "is_freeze_sensitive": True,
            "is_heat_sensitive": True,
            "storage_requirement": {"min_temp_c": 2.0, "max_temp_c": 8.0},
        },
    )
    assert res.status_code == 201, res.text
    return res.json()["id"]


def _inventory_record(client, token: str, phc_id: str, container_id: str, vaccine_id: str, batch: str, doses: int):
    res = client.post(
        "/api/inventory",
        headers=_headers(token),
        json={
            "phc_id": phc_id,
            "container_id": container_id,
            "vaccine_id": vaccine_id,
            "batch_number": batch,
            "expiry_date": "2027-06-30",
            "received_date": "2026-12-01",
            "quantity_doses": doses,
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_inventory_report_lists_only_approved_stock(client, seeded):
    officer = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    nurse = _sign_in(client, "NR-2001", TEMP_PASSWORD)
    container_id = _container_with_reading(client, officer, seeded["phc_a"], "ILR-RP-07", 4.0)
    vaccine_id = _vaccine(client, officer, "VAC-RP-01")

    # An officer entry is approved at once.
    _inventory_record(client, officer, seeded["phc_a"], container_id, vaccine_id, "BATCH-OK", 120)
    # A nurse entry waits for approval and must not appear in the report.
    _inventory_record(client, nurse, seeded["phc_a"], container_id, vaccine_id, "BATCH-PENDING", 50)

    preview = client.get("/api/reports/INVENTORY_STOCK", headers=_headers(officer))
    assert preview.status_code == 200
    body = preview.json()
    assert body["row_count"] == 1
    row = body["rows"][0]
    assert row[0] == "PHC-ND-01"
    assert row[1] == "ILR-RP-07"
    assert row[3] == "BATCH-OK"
    assert row[4] == "2027-06-30"
    assert row[6] == "OK"
    assert row[7] == "120"
    assert body["summary"][1] == {"label": "Approved doses", "value": "120"}


def test_audit_trail_report_lists_changes(client, seeded):
    officer = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    nurse = _sign_in(client, "NR-2001", TEMP_PASSWORD)
    container_id = _container_with_reading(client, officer, seeded["phc_a"], "ILR-RP-08", 4.0)
    vaccine_id = _vaccine(client, officer, "VAC-RP-02")

    record = _inventory_record(client, nurse, seeded["phc_a"], container_id, vaccine_id, "BATCH-AUD", 30)
    approved = client.post(f"/api/inventory/{record['id']}/approve", headers=_headers(officer))
    assert approved.status_code == 200

    preview = client.get("/api/reports/AUDIT_TRAIL", headers=_headers(officer))
    assert preview.status_code == 200
    body = preview.json()
    actions = {row[2] for row in body["rows"]}
    assert "INVENTORY_APPROVED" in actions
    assert body["row_count"] == len(body["rows"])

    # The export itself is also recorded in the trail.
    assert client.get(
        "/api/reports/AUDIT_TRAIL/export?format=csv", headers=_headers(officer)
    ).status_code == 200
    after = client.get("/api/reports/AUDIT_TRAIL", headers=_headers(officer)).json()
    assert "EXPORT_REPORT" in {row[2] for row in after["rows"]}


def test_empty_report_and_future_period(client, seeded):
    officer = _sign_in(client, "MO-1001", TEMP_PASSWORD)

    csv_res = client.get(
        "/api/reports/TEMPERATURE_COMPLIANCE/export?format=csv", headers=_headers(officer)
    )
    assert csv_res.status_code == 200
    lines = csv_res.content.decode("utf-8").strip().splitlines()
    assert len(lines) == 1
    assert lines[0].startswith("PHC,Container")

    pdf_res = client.get(
        "/api/reports/TEMPERATURE_COMPLIANCE/export?format=pdf", headers=_headers(officer)
    )
    assert pdf_res.status_code == 200
    assert pdf_res.content.startswith(b"%PDF")

    # A period with no readings returns no rows.
    future = client.get(
        "/api/reports/TEMPERATURE_COMPLIANCE?date_from=2027-01-01&date_to=2027-01-31",
        headers=_headers(officer),
    )
    assert future.status_code == 200
    assert future.json()["row_count"] == 0


def test_reports_are_officer_only_and_phc_scoped(client, seeded):
    officer = _sign_in(client, "MO-1001", TEMP_PASSWORD)
    nurse = _sign_in(client, "NR-2001", TEMP_PASSWORD)

    assert client.get("/api/reports", headers=_headers(nurse)).status_code == 403
    assert client.get("/api/reports/TEMPERATURE_COMPLIANCE", headers=_headers(nurse)).status_code == 403
    assert (
        client.get(
            "/api/reports/TEMPERATURE_COMPLIANCE/export?format=csv", headers=_headers(nurse)
        ).status_code
        == 403
    )

    _container_with_reading(client, officer, seeded["phc_a"], "ILR-RP-05", 4.0)
    _container_with_reading(client, officer, seeded["phc_b"], "ILR-RP-06", 4.0)

    all_rows = client.get("/api/reports/TEMPERATURE_COMPLIANCE", headers=_headers(officer)).json()
    assert {row[1] for row in all_rows["rows"]} == {"ILR-RP-05", "ILR-RP-06"}

    only_b = client.get(
        f"/api/reports/TEMPERATURE_COMPLIANCE?phc_id={seeded['phc_b']}",
        headers=_headers(officer),
    ).json()
    assert {row[1] for row in only_b["rows"]} == {"ILR-RP-06"}

    # A PHC outside the officer's assignments is refused.
    forbidden = client.get(
        f"/api/reports/TEMPERATURE_COMPLIANCE?phc_id={seeded['phc_c']}",
        headers=_headers(officer),
    )
    assert forbidden.status_code == 403

    bad_range = client.get(
        "/api/reports/TEMPERATURE_COMPLIANCE?date_from=2026-12-10&date_to=2026-12-01",
        headers=_headers(officer),
    )
    assert bad_range.status_code == 422
