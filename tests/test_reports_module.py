"""
Integration tests for the Reports & Export module:
- /reports page requires login and renders
- /api/reports/preview for temperature, alerts, and vaccines
- /api/reports/export for temperature, alerts, and vaccines as CSV and PDF
- Validation error on invalid report type or format
"""
import os
import unittest

from app import create_app
from extensions import db


class ReportsModuleTestCase(unittest.TestCase):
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

    def test_reports_page_preview_and_exports(self):
        unauth = self.client.get("/reports", follow_redirects=False)
        self.assertEqual(unauth.status_code, 302)

        self.assertEqual(self._login().status_code, 302)

        page = self.client.get("/reports")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"Reports &amp; data export", page.data)

        for rtype in ("temperature", "alerts", "vaccines"):
            prev = self.client.get(f"/api/reports/preview?type={rtype}")
            self.assertEqual(prev.status_code, 200)
            pdata = prev.get_json()
            self.assertTrue(pdata["success"])
            self.assertGreater(len(pdata["headers"]), 0)
            self.assertGreater(pdata["total"], 0)

            csv_res = self.client.get(f"/api/reports/export?type={rtype}&format=csv")
            self.assertEqual(csv_res.status_code, 200)
            self.assertIn("text/csv", csv_res.content_type)
            self.assertIn("attachment;", csv_res.headers.get("Content-Disposition", ""))
            self.assertIn(pdata["headers"][0].encode("utf-8"), csv_res.data)

            pdf_res = self.client.get(f"/api/reports/export?type={rtype}&format=pdf")
            self.assertEqual(pdf_res.status_code, 200)
            self.assertIn("application/pdf", pdf_res.content_type)
            self.assertTrue(pdf_res.data.startswith(b"%PDF-"))

        self.assertEqual(self.client.get("/api/reports/export?type=unknown&format=csv").status_code, 400)
        self.assertEqual(self.client.get("/api/reports/export?type=vaccines&format=xlsx").status_code, 400)


if __name__ == "__main__":
    unittest.main()
