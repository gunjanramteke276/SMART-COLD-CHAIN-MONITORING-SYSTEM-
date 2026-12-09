"""
Tests verifying the unified TelemetryService and pluggable TelemetryProvider contract:
- Default MockTelemetryProvider works end-to-end
- Swapping provider via TelemetryService.set_provider() feeds dashboard, graphs, alerts, and risk engine
"""
import os
import unittest
from datetime import datetime

from app import create_app
from extensions import db
from services.telemetry_service import TelemetryService


class _StubESP32Provider:
    source_name = "ESP32_HARDWARE"

    def generate_reading(self, previous, door_override=None, temp_scenario="normal"):
        return {
            "temperature": 9.8,
            "humidity": 63.0,
            "pressure": 1012.5,
            "battery_voltage": 3.52,
            "battery_enabled": True,
            "door_status": "Open" if door_override else "Closed",
            "rtc_timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

    def backfill_history(self, device, days=30):
        return 0


class TelemetryProviderSwapTestCase(unittest.TestCase):
    def setUp(self):
        os.environ["SKIP_AUTO_DB_INIT"] = "0"
        self.app = create_app("testing")
        self.client = self.app.test_client()
        self.ctx = self.app.app_context()
        self.ctx.push()
        TelemetryService.set_provider(None)

    def tearDown(self):
        TelemetryService.set_provider(None)
        db.session.remove()
        db.drop_all()
        self.ctx.pop()

    def test_swapping_provider_updates_dashboard_alerts_and_risk(self):
        self.client.post(
            "/login",
            data={"username": "operator_anita", "password": "password123"},
            follow_redirects=False,
        )

        # Swap MockTelemetryProvider for stub ESP32 provider
        TelemetryService.set_provider(_StubESP32Provider())
        packet = TelemetryService.record_from_provider()
        self.assertIsNotNone(packet)
        self.assertEqual(packet["data_source"], "ESP32_HARDWARE")
        self.assertEqual(packet["temperature"], 9.8)

        live = self.client.get("/api/telemetry/live").get_json()
        self.assertEqual(live["latest"]["temperature"], 9.8)
        self.assertEqual(live["risk_assessment"]["risk_level"], "High Risk")
        alert_types = {a["alert_type"] for a in live["recent_alerts"]}
        self.assertIn("HIGH_TEMP", alert_types)
        self.assertIn("LOW_BATTERY", alert_types)

    def test_esp32_is_default_provider_and_drives_all_modules(self):
        from config import DevelopmentConfig
        from services.esp32_provider import ESP32TelemetryProvider

        self.assertFalse(DevelopmentConfig.MOCK_TELEMETRY_ENABLED)
        self.assertIsInstance(TelemetryService.get_provider(), ESP32TelemetryProvider)

        self.client.post(
            "/login",
            data={"username": "operator_anita", "password": "password123"},
            follow_redirects=False,
        )

        # Push real ESP32 payload
        res = self.client.post(
            "/api/esp32/telemetry",
            json={
                "temperature": 9.3,
                "humidity": 60.5,
                "pressure": 1014.2,
                "battery_voltage": 3.50,
                "battery_enabled": True,
                "door_status": "Closed",
            },
        )
        self.assertEqual(res.status_code, 200)

        live = self.client.get("/api/telemetry/live").get_json()
        self.assertTrue(live["hardware_status"]["esp32_connected"])
        self.assertEqual(live["latest"]["data_source"], "ESP32_HARDWARE")
        self.assertEqual(live["risk_assessment"]["risk_level"], "High Risk")

        hist = self.client.get("/api/telemetry/history?range=24h").get_json()
        self.assertTrue(hist["success"])
        self.assertGreater(hist["count"], 0)

        rep = self.client.get("/api/reports/export?type=temperature&format=csv")
        self.assertEqual(rep.status_code, 200)
        self.assertIn(b"ESP32_HARDWARE", rep.data)


if __name__ == "__main__":
    unittest.main()

