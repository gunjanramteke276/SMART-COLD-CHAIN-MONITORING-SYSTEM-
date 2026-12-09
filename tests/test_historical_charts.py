"""
Integration tests for Historical Telemetry Charts:
- /api/telemetry/history for 24h, 7d, 30d ranges
- Validation error on invalid range
- Temperature, humidity, and pressure values + summary stats
- Dashboard page renders historical chart canvases and range buttons
"""
import os
import unittest

from app import create_app
from extensions import db


class HistoricalChartsTestCase(unittest.TestCase):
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

    def test_historical_telemetry_ranges_and_dashboard(self):
        self.assertEqual(self._login().status_code, 302)

        # Dashboard HTML contains historical canvases and range selectors
        dash = self.client.get("/dashboard")
        self.assertEqual(dash.status_code, 200)
        self.assertIn(b"histTempChart", dash.data)
        self.assertIn(b"histHumidityChart", dash.data)
        self.assertIn(b"histPressureChart", dash.data)
        self.assertIn(b"Last 24 hours", dash.data)
        self.assertIn(b"Last 7 days", dash.data)
        self.assertIn(b"Last 30 days", dash.data)

        counts = {}
        for rng in ("24h", "7d", "30d"):
            res = self.client.get(f"/api/telemetry/history?range={rng}")
            self.assertEqual(res.status_code, 200)
            payload = res.get_json()
            self.assertTrue(payload["success"])
            self.assertEqual(payload["range"], rng)
            self.assertGreater(payload["count"], 0)
            counts[rng] = payload["count"]

            first = payload["items"][0]
            self.assertIsNotNone(first["temperature"])
            self.assertIsNotNone(first["humidity"])
            self.assertIsNotNone(first["pressure"])
            self.assertIn("temperature", payload["summary"])
            self.assertIn("humidity", payload["summary"])
            self.assertIn("pressure", payload["summary"])

        self.assertLessEqual(counts["24h"], counts["7d"])
        self.assertLessEqual(counts["7d"], counts["30d"])

        # Invalid range returns 400
        bad = self.client.get("/api/telemetry/history?range=90d")
        self.assertEqual(bad.status_code, 400)


if __name__ == "__main__":
    unittest.main()
