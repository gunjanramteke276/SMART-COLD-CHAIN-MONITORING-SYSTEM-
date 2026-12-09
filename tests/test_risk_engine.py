"""
Integration tests for the rule-based Cold Chain Risk Engine:
- Low Risk, Medium Risk, High Risk classification
- Temperature outside safe range increases risk
- Door open too long creates a warning
- Low battery creates a warning
- /api/telemetry/live, /api/risk/evaluate, and /dashboard integration
"""
import os
import unittest
from datetime import datetime, timedelta

from app import create_app
from extensions import db
from database.models import Device, Telemetry
from services.risk_engine import ColdChainRiskEngine


class RiskEngineTestCase(unittest.TestCase):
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

    def _add_telemetry(self, device, temp=4.5, door="Closed", battery=3.95, offset_sec=0):
        ts = datetime.now() + timedelta(seconds=offset_sec)
        row = Telemetry(
            device_id=device.id,
            refrigerator_id=device.refrigerator_id,
            recorded_at=ts,
            rtc_timestamp=ts.strftime("%Y-%m-%d %H:%M:%S"),
            temperature=temp,
            humidity=58.0,
            pressure=1013.2,
            pressure_enabled=True,
            door_status=door,
            buzzer_active=(temp < 2.0 or temp > 8.0 or door == "Open"),
            temp_status="Safe" if 2.0 <= temp <= 8.0 else "High Temperature",
            battery_voltage=battery,
            battery_enabled=battery is not None,
            data_source="MOCK",
            created_at=ts,
        )
        db.session.add(row)
        db.session.commit()
        return row

    def test_low_medium_high_risk_rules(self):
        device = Device.query.first()
        self.assertIsNotNone(device)

        # 1. Safe conditions -> Low Risk
        safe_row = self._add_telemetry(device, temp=4.8, door="Closed", battery=3.95)
        low_res = ColdChainRiskEngine.evaluate(device, device.refrigerator, safe_row)
        self.assertEqual(low_res["risk_level"], "Low Risk")
        self.assertLess(low_res["risk_score"], 25.0)

        # 2. Low battery -> Medium Risk + LOW_BATTERY warning
        bat_row = self._add_telemetry(device, temp=4.8, door="Closed", battery=3.50, offset_sec=10)
        bat_res = ColdChainRiskEngine.evaluate(device, device.refrigerator, bat_row)
        self.assertEqual(bat_res["risk_level"], "Medium Risk")
        self.assertTrue(bat_res["factors"]["low_battery"])
        self.assertTrue(any(w["code"] == "LOW_BATTERY" for w in bat_res["warnings"]))

        # 3. Door open too long (>= 60s) -> Medium Risk + DOOR_OPEN_TOO_LONG warning
        self._add_telemetry(device, temp=4.8, door="Open", battery=3.95, offset_sec=20)
        door_row = self._add_telemetry(device, temp=4.8, door="Open", battery=3.95, offset_sec=95)
        door_res = ColdChainRiskEngine.evaluate(device, device.refrigerator, door_row)
        self.assertEqual(door_res["risk_level"], "Medium Risk")
        self.assertTrue(door_res["factors"]["door_open_too_long"])
        self.assertTrue(any(w["code"] == "DOOR_OPEN_TOO_LONG" for w in door_res["warnings"]))

        # 4. Temperature outside safe range -> High Risk
        high_row = self._add_telemetry(device, temp=10.8, door="Closed", battery=3.95, offset_sec=110)
        high_res = ColdChainRiskEngine.evaluate(device, device.refrigerator, high_row)
        self.assertEqual(high_res["risk_level"], "High Risk")
        self.assertTrue(high_res["factors"]["temperature_out_of_range"])
        self.assertTrue(any(w["code"] == "HIGH_TEMP" for w in high_res["warnings"]))

    def test_dashboard_and_api_include_risk(self):
        self.assertEqual(self._login().status_code, 302)

        dash = self.client.get("/dashboard")
        self.assertEqual(dash.status_code, 200)
        self.assertIn(b"riskEngineCard", dash.data)
        self.assertIn(b"riskLevelBadge", dash.data)

        live = self.client.get("/api/telemetry/live").get_json()
        self.assertTrue(live["success"])
        self.assertIn("risk_assessment", live)
        self.assertIn(live["risk_assessment"]["risk_level"], ("Low Risk", "Medium Risk", "High Risk"))

        eval_res = self.client.get("/api/risk/evaluate")
        self.assertEqual(eval_res.status_code, 200)
        self.assertTrue(eval_res.get_json()["success"])


if __name__ == "__main__":
    unittest.main()
