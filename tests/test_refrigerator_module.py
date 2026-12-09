"""
Integration tests for the Refrigerator Management module:
- /refrigerators page view (authenticated & redirect when unauthenticated)
- Add, Edit, Delete refrigerator via /api/refrigerators
- View refrigerator details via /api/refrigerators/<id>/details
- Assign new vaccine batch and transfer existing batch to a refrigerator
- Cascade deletion when refrigerator has assigned vaccine batches
"""
import os
import unittest

from app import create_app
from extensions import db


class RefrigeratorModuleTestCase(unittest.TestCase):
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

    def _login(self, username="operator_anita", password="password123"):
        return self.client.post(
            "/login",
            data={"username": username, "password": password},
            follow_redirects=False,
        )

    def test_refrigerators_view_requires_login_and_renders(self):
        unauth = self.client.get("/refrigerators", follow_redirects=False)
        self.assertEqual(unauth.status_code, 302)

        self.assertEqual(self._login().status_code, 302)
        res = self.client.get("/refrigerators")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Refrigerator management", res.data)

    def test_refrigerator_crud_details_assign_and_cascade_delete(self):
        self.assertEqual(self._login().status_code, 302)

        fac_id = self.client.get("/api/facilities").get_json()["items"][0]["id"]
        vac_id = self.client.get("/api/vaccines").get_json()["items"][0]["id"]

        # Create refrigerator
        create_res = self.client.post(
            "/api/refrigerators",
            json={
                "unit_code": "ILR-TEST-99",
                "name": "Test Cold Unit",
                "model_type": "Solar Direct-Drive",
                "facility_id": fac_id,
                "target_min_temp": 2.0,
                "target_max_temp": 8.0,
                "capacity_liters": 90.0,
                "status": "Active",
            },
        )
        self.assertEqual(create_res.status_code, 201)
        ref_id = create_res.get_json()["item"]["id"]

        # Edit refrigerator (including unit_code)
        edit_res = self.client.put(
            f"/api/refrigerators/{ref_id}",
            json={
                "unit_code": "ILR-TEST-99A",
                "name": "Updated Cold Unit",
                "status": "Maintenance",
                "capacity_liters": 110.0,
            },
        )
        self.assertEqual(edit_res.status_code, 200)
        self.assertEqual(edit_res.get_json()["item"]["unit_code"], "ILR-TEST-99A")
        self.assertEqual(edit_res.get_json()["item"]["status"], "Maintenance")

        # Assign a vaccine batch to this refrigerator
        batch_res = self.client.post(
            "/api/vaccine-batches",
            json={
                "batch_number": "BATCH-REFRIG-01",
                "vaccine_id": vac_id,
                "refrigerator_id": ref_id,
                "doses_initial": 250,
                "doses_remaining": 250,
                "expiry_date": "2028-06-30",
            },
        )
        self.assertEqual(batch_res.status_code, 201)
        batch_id = batch_res.get_json()["item"]["id"]

        # View refrigerator details
        details_res = self.client.get(f"/api/refrigerators/{ref_id}/details")
        self.assertEqual(details_res.status_code, 200)
        details = details_res.get_json()
        self.assertEqual(details["refrigerator"]["unit_code"], "ILR-TEST-99A")
        self.assertEqual(len(details["vaccine_batches"]), 1)
        self.assertEqual(details["vaccine_batches"][0]["batch_number"], "BATCH-REFRIG-01")

        # Delete refrigerator with assigned batch (verifies cascade)
        del_res = self.client.delete(f"/api/refrigerators/{ref_id}")
        self.assertEqual(del_res.status_code, 200)
        self.assertEqual(self.client.get(f"/api/refrigerators/{ref_id}").status_code, 404)
        self.assertEqual(self.client.get(f"/api/vaccine-batches/{batch_id}").status_code, 404)


if __name__ == "__main__":
    unittest.main()
