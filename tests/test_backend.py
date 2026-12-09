"""Focused tests for the rebuilt backend."""
import os
import unittest

os.environ.setdefault("SKIP_AUTO_DB_INIT", "1")

from app import create_app  # noqa: E402
from database.models import Alert, Refrigerator  # noqa: E402
from database.seed import seed_default_data  # noqa: E402
from extensions import db  # noqa: E402


class BackendTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app("testing")
        self.context = self.app.app_context()
        self.context.push()
        db.create_all()
        seed_default_data()
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def login(self):
        return self.client.post(
            "/login",
            data={"username": "operator_anita", "password": "password123"},
        )

    # ------------------------------------------------------------------ auth
    def test_login_and_pages(self):
        self.assertEqual(self.client.get("/dashboard").status_code, 302)

        response = self.login()
        self.assertEqual(response.status_code, 302)
        self.assertIn("/dashboard", response.headers["Location"])

        for path in ("/dashboard", "/sensors", "/alerts", "/device-status",
                     "/vaccines", "/refrigerators", "/reports"):
            self.assertEqual(self.client.get(path).status_code, 200, path)

    def test_api_requires_login(self):
        response = self.client.get("/api/telemetry/live")
        self.assertEqual(response.status_code, 401)

    # -------------------------------------------------------------- telemetry
    def test_live_payload_shape(self):
        self.login()
        payload = self.client.get("/api/telemetry/live").get_json()

        self.assertTrue(payload["success"])
        self.assertIn("latest", payload)
        self.assertIn("history", payload)
        self.assertIn("lcd", payload)
        self.assertIn("hardware_status", payload)

        risk = payload["risk_assessment"]
        self.assertIn(risk["risk_level"], ("Low Risk", "Medium Risk", "High Risk"))
        self.assertTrue(0 <= risk["risk_score"] <= 100)
        self.assertEqual(risk["temperature_prediction"]["labels"][-1], "2 hours")

    def test_high_temperature_ingest_creates_alert(self):
        response = self.client.post("/api/esp32/telemetry", json={
            "temperature": 12.5,
            "humidity": 60,
            "pressure": 1012.0,
            "door_status": "Closed",
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["buzzer_command"], 1)

        alert = Alert.query.filter_by(alert_type="HIGH_TEMP").order_by(Alert.id.desc()).first()
        self.assertEqual(alert.temperature_at_trigger, 12.5)
        self.assertEqual(alert.severity, "Critical")

    def test_door_open_alert_and_acknowledge(self):
        self.client.post("/api/esp32/telemetry", json={
            "temperature": 5.0,
            "door_status": "Open",
        })
        alert = Alert.query.filter_by(alert_type="DOOR_OPEN").order_by(Alert.id.desc()).first()
        self.assertFalse(alert.acknowledged)

        self.login()
        response = self.client.post(f"/api/alerts/acknowledge/{alert.id}")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(db.session.get(Alert, alert.id).acknowledged)

    def test_acknowledge_all_alerts(self):
        self.login()
        response = self.client.post("/api/alerts/clear-all")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Alert.query.filter_by(acknowledged=False).count(), 0)

    def test_simulate_and_history(self):
        self.login()
        packet = self.client.post(
            "/api/telemetry/simulate-step",
            json={"temp_scenario": "high"},
        ).get_json()["packet"]
        self.assertGreater(packet["temperature"], 8.0)

        history = self.client.get("/api/telemetry/history?range=24h").get_json()
        self.assertTrue(history["success"])
        self.assertGreater(history["count"], 0)
        self.assertIsNotNone(history["summary"]["temperature"]["avg"])

    def test_toggle_bmp280(self):
        self.login()
        response = self.client.post("/api/hardware/toggle-bmp280", json={"enabled": False})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.get_json()["bmp280_enabled"])

        payload = self.client.get("/api/telemetry/live").get_json()
        self.assertFalse(payload["hardware_status"]["bmp280_enabled"])

    # ------------------------------------------------------------------- CRUD
    def test_refrigerator_crud_and_details(self):
        self.login()
        facility = self.client.get("/api/facilities").get_json()["items"][0]

        created = self.client.post("/api/refrigerators", json={
            "unit_code": "ILR-777",
            "name": "Test Unit",
            "model_type": "Medical Grade Refrigerator",
            "facility_id": facility["id"],
            "target_min_temp": 2.0,
            "target_max_temp": 8.0,
            "capacity_liters": 80,
            "status": "Active",
        })
        self.assertEqual(created.status_code, 201)
        unit = created.get_json()["item"]

        updated = self.client.put(f"/api/refrigerators/{unit['id']}", json={"status": "Maintenance"})
        self.assertEqual(updated.get_json()["item"]["status"], "Maintenance")

        details = self.client.get(f"/api/refrigerators/{unit['id']}/details").get_json()
        self.assertTrue(details["success"])
        self.assertEqual(details["refrigerator"]["unit_code"], "ILR-777")

        self.assertEqual(self.client.delete(f"/api/refrigerators/{unit['id']}").status_code, 200)
        self.assertIsNone(db.session.get(Refrigerator, unit["id"]))

    def test_invalid_refrigerator_temperature_range(self):
        self.login()
        facility = self.client.get("/api/facilities").get_json()["items"][0]
        response = self.client.post("/api/refrigerators", json={
            "unit_code": "ILR-888",
            "name": "Bad Range",
            "facility_id": facility["id"],
            "target_min_temp": 9.0,
            "target_max_temp": 2.0,
        })
        self.assertEqual(response.status_code, 400)

    def test_vaccine_batch_flow(self):
        self.login()
        vaccine = self.client.post("/api/vaccines", json={
            "code": "VAC-TEST",
            "name": "Test Vaccine",
            "manufacturer": "Test Labs",
        }).get_json()["item"]

        rule = self.client.post("/api/storage-rules", json={
            "vaccine_id": vaccine["id"],
            "min_temp_c": 2,
            "max_temp_c": 8,
        })
        self.assertEqual(rule.status_code, 201)

        refrigerator = self.client.get("/api/refrigerators").get_json()["items"][0]
        batch = self.client.post("/api/vaccine-batches", json={
            "batch_number": "TEST-001",
            "vaccine_id": vaccine["id"],
            "refrigerator_id": refrigerator["id"],
            "doses_initial": 50,
            "doses_remaining": 50,
            "expiry_date": "2027-01-01",
        })
        self.assertEqual(batch.status_code, 201)
        created = batch.get_json()["item"]
        self.assertEqual(created["status"], "In Storage")

        too_many = self.client.put(
            f"/api/vaccine-batches/{created['id']}", json={"doses_remaining": 99}
        )
        self.assertEqual(too_many.status_code, 400)

        updated = self.client.put(
            f"/api/vaccine-batches/{created['id']}", json={"doses_remaining": 40}
        )
        self.assertEqual(updated.get_json()["item"]["doses_remaining"], 40)

    # ---------------------------------------------------------------- reports
    def test_report_preview_and_csv_export(self):
        self.login()
        preview = self.client.get("/api/reports/preview?type=temperature&range=24h").get_json()
        self.assertTrue(preview["success"])
        self.assertGreater(len(preview["headers"]), 0)

        export = self.client.get("/api/reports/export?type=alerts&format=csv")
        self.assertEqual(export.status_code, 200)
        self.assertIn("text/csv", export.headers["Content-Type"])
        self.assertIn(b"Alert", export.data)


if __name__ == "__main__":
    unittest.main()
