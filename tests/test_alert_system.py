"""
Integration tests for the Alert System:
- High Temperature (HIGH_TEMP)
- Low Temperature (LOW_TEMP)
- Door Open (DOOR_OPEN)
- Low Battery (LOW_BATTERY)
- Device Offline (DEVICE_OFFLINE)
Verifies alerts are persisted in the database and returned for dashboard display.
"""
import os
import unittest
from datetime import datetime, timedelta

from app import create_app
from extensions import db
from database.models import Alert, Device
from services.telemetry_service import TelemetryService


class AlertSystemTestCase(unittest.TestCase):
    def setUp(self):
        os.environ["SKIP_AUTO_DB_INIT"] = "0"
        self.app = create_app("testing")
        self.client = self.app.test_client()
        self.ctx = self.app.app_context()
        self.ctx.push()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.ctx.pop()

    def _login(self):
        return self.client.post(
            "/login",
            data={"username": "operator_anita", "password": "password123"},
            follow_redirects=False,
        )

    def test_all_five_alert_types_stored_and_displayed(self):
        self.assertEqual(self._login().status_code, 302)
        device = Device.query.first()
        self.assertIsNotNone(device)

        # 1. High Temperature
        TelemetryService.ingest_telemetry(
            temperature=10.5, humidity=55.0, door_status="Closed",
            data_source="SIMULATED", device_uid=device.device_uid,
        )
        # 2. Low Temperature
        TelemetryService.ingest_telemetry(
            temperature=0.5, humidity=55.0, door_status="Closed",
            data_source="SIMULATED", device_uid=device.device_uid,
        )
        # 3. Door Open
        TelemetryService.ingest_telemetry(
            temperature=4.5, humidity=55.0, door_status="Open",
            data_source="SIMULATED", device_uid=device.device_uid,
        )
        # 4. Low Battery
        TelemetryService.ingest_telemetry(
            temperature=4.5, humidity=55.0, door_status="Closed",
            battery_voltage=3.45, battery_enabled=True,
            data_source="ESP32_HARDWARE", device_uid=device.device_uid,
        )
        # 5. Device Offline (simulate stale heartbeat > timeout)
        device.last_heartbeat_at = datetime.now() - timedelta(seconds=120)
        db.session.commit()

        live = self.client.get("/api/telemetry/live").get_json()
        self.assertTrue(live["success"])

        stored_types = {a.alert_type for a in Alert.query.all()}
        for expected in ("HIGH_TEMP", "LOW_TEMP", "DOOR_OPEN", "LOW_BATTERY", "DEVICE_OFFLINE"):
            self.assertIn(expected, stored_types)

        # Verify dashboard recent_alerts and /api/alerts expose the newly generated alerts
        recent_types = {a["alert_type"] for a in live["recent_alerts"]}
        self.assertIn("DEVICE_OFFLINE", recent_types)
        self.assertIn("LOW_BATTERY", recent_types)

        all_alerts = self.client.get("/api/alerts?limit=20").get_json()["alerts"]
        api_types = {a["alert_type"] for a in all_alerts}
        for expected in ("HIGH_TEMP", "LOW_TEMP", "DOOR_OPEN", "LOW_BATTERY", "DEVICE_OFFLINE"):
            self.assertIn(expected, api_types)


if __name__ == "__main__":
    unittest.main()

