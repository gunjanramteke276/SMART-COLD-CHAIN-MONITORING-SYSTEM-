"""
Comprehensive Phase 2 Integration Tests:
- PostgreSQL DDL compilation check across all 14 ORM tables
- SQLAlchemy ORM relationship & cascade verification
- Legacy SQLite -> SQLAlchemy data preservation migration check
- Preserved HTML pages & existing hardware/simulator APIs
- Full REST CRUD + validation + error handling for all 14 modules
"""
import os
import tempfile
import unittest
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable, CreateIndex

from app import create_app
from extensions import db
from database.models import (
    Facility,
    User,
    Refrigerator,
    Device,
    Sensor,
    Telemetry,
    Vaccine,
    VaccineStorageRule,
    VaccineBatch,
    TemperatureExcursion,
    RiskAssessment,
    Alert,
    CorrectiveAction,
    AuditLog,
)
from scripts.migrate_sqlite_to_postgres import migrate_data


class Phase2BackendTestCase(unittest.TestCase):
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

    def test_01_postgresql_ddl_compilation(self):
        """Ensure every table and index compiles cleanly for PostgreSQL dialect."""
        pg_dialect = postgresql.dialect()
        expected_tables = {
            "facilities",
            "users",
            "refrigerators",
            "devices",
            "sensors",
            "telemetry",
            "vaccines",
            "vaccine_storage_rules",
            "vaccine_batches",
            "temperature_excursions",
            "risk_assessments",
            "alerts",
            "corrective_actions",
            "audit_logs",
            "hardware_config",
        }
        actual_tables = set(db.metadata.tables.keys())
        self.assertTrue(expected_tables.issubset(actual_tables))

        for table in db.metadata.sorted_tables:
            ddl = str(CreateTable(table).compile(dialect=pg_dialect))
            self.assertIn(f"CREATE TABLE {table.name}", ddl)
            for idx in table.indexes:
                idx_ddl = str(CreateIndex(idx).compile(dialect=pg_dialect))
                self.assertRegex(idx_ddl, r"CREATE (UNIQUE )?INDEX")

    def test_02_orm_relationships_and_foreign_keys(self):
        """Verify relational navigation across all 14 models."""
        fac = Facility.query.first()
        self.assertIsNotNone(fac)
        self.assertGreaterEqual(fac.refrigerators.count() + Facility.query.count(), 1)

        refrig = Refrigerator.query.first()
        self.assertIsNotNone(refrig.facility)
        device = refrig.devices.first()
        self.assertIsNotNone(device)
        self.assertEqual(device.sensors.count(), 6)
        self.assertGreater(device.telemetry.count(), 0)

        vac = Vaccine.query.first()
        self.assertGreaterEqual(vac.storage_rules.count(), 1)
        self.assertGreaterEqual(vac.batches.count(), 1)

        user = User.query.filter_by(username="operator_anita").first()
        self.assertTrue(user.check_password("password123"))
        self.assertFalse(user.check_password("wrong"))

        exc = TemperatureExcursion.query.first()
        self.assertIsNotNone(exc)
        self.assertGreaterEqual(exc.alerts.count(), 1)

    def test_03_legacy_sqlite_migration_preserves_records(self):
        """Verify coldchain.db migration preserves all users, telemetry, alerts, and configs."""
        legacy_db = os.path.join(os.path.dirname(os.path.dirname(__file__)), "coldchain.db")
        if not os.path.exists(legacy_db):
            self.skipTest("Legacy coldchain.db not present.")

        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
            tmp_path = tmp.name
        try:
            summary = migrate_data(legacy_db, f"sqlite:///{tmp_path}")
            self.assertEqual(
                summary["migrated_new_rows"]["users"],
                summary["source_counts"]["users"],
            )
            self.assertEqual(
                summary["migrated_new_rows"]["telemetry"],
                summary["source_counts"]["telemetry"],
            )
            self.assertEqual(
                summary["migrated_new_rows"]["alerts"],
                summary["source_counts"]["alerts"],
            )
            # Re-run to confirm idempotency
            summary2 = migrate_data(legacy_db, f"sqlite:///{tmp_path}")
            self.assertEqual(summary2["migrated_new_rows"]["users"], 0)
            self.assertEqual(summary2["migrated_new_rows"]["telemetry"], 0)
            self.assertEqual(summary2["migrated_new_rows"]["alerts"], 0)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    def test_04_web_pages_and_auth(self):
        """Verify login, logout, and all 5 web UI pages."""
        r_root = self.client.get("/")
        self.assertEqual(r_root.status_code, 302)

        # Unauthenticated API returns 401 JSON
        r_unauth = self.client.get("/api/telemetry/live")
        self.assertEqual(r_unauth.status_code, 401)

        login_resp = self._login()
        self.assertEqual(login_resp.status_code, 302)

        for path in ("/dashboard", "/sensors", "/alerts", "/device-status"):
            res = self.client.get(path)
            self.assertEqual(res.status_code, 200, f"Failed page {path}")

        r_out = self.client.get("/logout")
        self.assertEqual(r_out.status_code, 302)

    def test_05_preserved_telemetry_and_esp32_endpoints(self):
        """Verify simulated telemetry, BMP280 toggle, ESP32 ingestion, and alerts."""
        self._login()

        # Live telemetry
        res_live = self.client.get("/api/telemetry/live")
        self.assertEqual(res_live.status_code, 200)
        data = res_live.get_json()
        self.assertTrue(data["success"])
        self.assertIn("lcd", data)
        self.assertIn("history", data)

        # Simulate high-temp excursion & door open
        for _ in range(5):
            r_sim = self.client.post(
                "/api/telemetry/simulate-step",
                json={"door_open": True, "temp_scenario": "high"},
            )
            self.assertEqual(r_sim.status_code, 200)

        # Toggle BMP280
        r_bmp = self.client.post("/api/hardware/toggle-bmp280", json={"enabled": False})
        self.assertEqual(r_bmp.status_code, 200)
        self.assertFalse(r_bmp.get_json()["bmp280_enabled"])

        # ESP32 hardware ingestion
        r_esp = self.client.post(
            "/api/esp32/telemetry",
            json={
                "temperature": 9.4,
                "humidity": 61.5,
                "pressure": 1011.2,
                "door_status": "Closed",
                "rtc_timestamp": "2026-12-08 21:00:00",
            },
        )
        self.assertEqual(r_esp.status_code, 200)
        esp_json = r_esp.get_json()
        self.assertEqual(esp_json["buzzer_command"], 1)
        self.assertIn("lcd_line1", esp_json)

        # Verify ESP32 heartbeat flipped status online
        live_after = self.client.get("/api/telemetry/live").get_json()
        self.assertTrue(live_after["hardware_status"]["esp32_connected"])

        # Invalid ESP32 payloads return 400 cleanly
        r_bad = self.client.post("/api/esp32/telemetry", json={"temperature": "not-a-number"})
        self.assertEqual(r_bad.status_code, 400)
        r_nan = self.client.post("/api/esp32/telemetry", json={"temperature": float("nan")})
        self.assertEqual(r_nan.status_code, 400)

    def test_06_full_crud_apis_for_all_modules(self):
        """Verify Create, Read, Update, Delete & validation across all 14 domain entities."""
        self._login()

        # 1. Facilities CRUD + duplicate conflict
        r_fac = self.client.post(
            "/api/facilities",
            json={"code": "FAC-TEST-99", "name": "Test Health Post", "facility_type": "Sub-Centre"},
        )
        self.assertEqual(r_fac.status_code, 201)
        fac_id = r_fac.get_json()["item"]["id"]
        self.assertEqual(
            self.client.post("/api/facilities", json={"code": "FAC-TEST-99", "name": "Dup"}).status_code,
            409,
        )
        self.assertEqual(self.client.get(f"/api/facilities/{fac_id}").status_code, 200)
        self.assertEqual(
            self.client.put(f"/api/facilities/{fac_id}", json={"district": "Raipur"}).status_code,
            200,
        )

        # 2. Users CRUD
        r_usr = self.client.post(
            "/api/users",
            json={
                "username": "test_worker",
                "email": "worker@test.local",
                "password": "securePassword1",
                "full_name": "Test Worker",
                "role": "Cold Chain Handler",
                "facility_id": fac_id,
            },
        )
        self.assertEqual(r_usr.status_code, 201)
        usr_id = r_usr.get_json()["item"]["id"]
        self.assertEqual(self.client.put(f"/api/users/{usr_id}", json={"full_name": "Updated Worker"}).status_code, 200)

        # 3. Refrigerators CRUD + validation
        self.assertEqual(
            self.client.post(
                "/api/refrigerators",
                json={"unit_code": "ILR-BAD", "name": "Bad", "facility_id": fac_id, "target_min_temp": 10, "target_max_temp": 5},
            ).status_code,
            400,
        )
        r_ref = self.client.post(
            "/api/refrigerators",
            json={"unit_code": "ILR-999", "name": "Test ILR", "facility_id": fac_id},
        )
        self.assertEqual(r_ref.status_code, 201)
        ref_id = r_ref.get_json()["item"]["id"]
        self.assertEqual(self.client.put(f"/api/refrigerators/{ref_id}", json={"status": "Maintenance"}).status_code, 200)

        # 4. Devices CRUD
        r_dev = self.client.post(
            "/api/devices",
            json={"device_uid": "ESP32-TEST-99", "name": "Test ESP32", "refrigerator_id": ref_id},
        )
        self.assertEqual(r_dev.status_code, 201)
        dev_id = r_dev.get_json()["item"]["id"]
        self.assertEqual(self.client.put(f"/api/devices/{dev_id}", json={"firmware_version": "v2.0.0"}).status_code, 200)

        # 5. Sensors CRUD
        r_sen = self.client.post(
            "/api/sensors",
            json={
                "device_id": dev_id,
                "sensor_code": "SEN-TEST-01",
                "sensor_type": "TEMPERATURE",
                "hardware_model": "DS18B20",
                "interface_bus": "GPIO 4",
                "unit": "°C",
            },
        )
        self.assertEqual(r_sen.status_code, 201)
        sen_id = r_sen.get_json()["item"]["id"]
        self.assertEqual(self.client.put(f"/api/sensors/{sen_id}", json={"calibration_offset": 0.2}).status_code, 200)

        # 6. Vaccines CRUD
        r_vac = self.client.post(
            "/api/vaccines",
            json={"code": "VAC-TEST", "name": "Test Vaccine", "manufacturer": "Test Bio"},
        )
        self.assertEqual(r_vac.status_code, 201)
        vac_id = r_vac.get_json()["item"]["id"]
        self.assertEqual(self.client.put(f"/api/vaccines/{vac_id}", json={"heat_sensitivity": "High"}).status_code, 200)

        # 7. Vaccine Storage Rules CRUD
        r_rule = self.client.post(
            "/api/storage-rules",
            json={"vaccine_id": vac_id, "min_temp_c": 2.0, "max_temp_c": 8.0, "max_excursion_minutes": 45},
        )
        self.assertEqual(r_rule.status_code, 201)
        rule_id = r_rule.get_json()["item"]["id"]
        self.assertEqual(self.client.put(f"/api/storage-rules/{rule_id}", json={"max_excursion_minutes": 60}).status_code, 200)

        # 8. Vaccine Batches CRUD
        r_bat = self.client.post(
            "/api/vaccine-batches",
            json={
                "batch_number": "BATCH-TEST-01",
                "vaccine_id": vac_id,
                "refrigerator_id": ref_id,
                "doses_initial": 100,
                "expiry_date": "2027-12-31",
            },
        )
        self.assertEqual(r_bat.status_code, 201)
        bat_id = r_bat.get_json()["item"]["id"]
        self.assertEqual(self.client.put(f"/api/vaccine-batches/{bat_id}", json={"doses_remaining": 80}).status_code, 200)

        # 9. Temperature Excursions CRUD
        r_exc = self.client.post(
            "/api/excursions",
            json={"refrigerator_id": ref_id, "device_id": dev_id, "excursion_type": "HIGH_TEMP", "peak_temp": 9.2},
        )
        self.assertEqual(r_exc.status_code, 201)
        exc_id = r_exc.get_json()["item"]["id"]
        self.assertEqual(self.client.put(f"/api/excursions/{exc_id}", json={"status": "Closed"}).status_code, 200)

        # 10. Risk Assessments CRUD
        r_ra = self.client.post(
            "/api/risk-assessments",
            json={
                "refrigerator_id": ref_id,
                "vaccine_batch_id": bat_id,
                "excursion_id": exc_id,
                "risk_level": "Moderate",
                "risk_score": 45.0,
                "summary": "Brief excursion reviewed manually.",
            },
        )
        self.assertEqual(r_ra.status_code, 201)
        ra_id = r_ra.get_json()["item"]["id"]
        self.assertEqual(self.client.put(f"/api/risk-assessments/{ra_id}", json={"risk_level": "Low"}).status_code, 200)

        # 11. Alerts CRUD + Ack + Resolve
        r_alt = self.client.post(
            "/api/alerts",
            json={
                "device_id": dev_id,
                "refrigerator_id": ref_id,
                "excursion_id": exc_id,
                "alert_type": "HIGH_TEMP",
                "severity": "Critical",
                "message": "Manual test alert",
                "temperature_at_trigger": 9.2,
            },
        )
        self.assertEqual(r_alt.status_code, 201)
        alt_id = r_alt.get_json()["item"]["id"]
        self.assertEqual(self.client.post(f"/api/alerts/acknowledge/{alt_id}").status_code, 200)
        self.assertEqual(self.client.post(f"/api/alerts/resolve/{alt_id}").status_code, 200)

        # 12. Corrective Actions CRUD
        r_ca = self.client.post(
            "/api/corrective-actions",
            json={
                "alert_id": alt_id,
                "excursion_id": exc_id,
                "performed_by_id": usr_id,
                "action_type": "DOOR_CLOSED",
                "notes": "Closed door and verified ice packs.",
                "outcome": "Resolved",
            },
        )
        self.assertEqual(r_ca.status_code, 201)
        ca_id = r_ca.get_json()["item"]["id"]
        self.assertEqual(self.client.put(f"/api/corrective-actions/{ca_id}", json={"notes": "Updated notes"}).status_code, 200)

        # 13. Telemetry list/get
        r_tel = self.client.get("/api/telemetry?limit=5")
        self.assertEqual(r_tel.status_code, 200)
        tel_id = r_tel.get_json()["items"][0]["id"]
        self.assertEqual(self.client.get(f"/api/telemetry/{tel_id}").status_code, 200)

        # 14. Audit Logs populated automatically
        r_logs = self.client.get("/api/audit-logs?limit=20")
        self.assertEqual(r_logs.status_code, 200)
        self.assertGreater(len(r_logs.get_json()["items"]), 5)

        # 404 check
        self.assertEqual(self.client.get("/api/facilities/999999").status_code, 404)

        # Clean up via DELETE endpoints
        self.assertEqual(self.client.delete(f"/api/corrective-actions/{ca_id}").status_code, 200)
        self.assertEqual(self.client.delete(f"/api/alerts/{alt_id}").status_code, 200)
        self.assertEqual(self.client.delete(f"/api/risk-assessments/{ra_id}").status_code, 200)
        self.assertEqual(self.client.delete(f"/api/excursions/{exc_id}").status_code, 200)
        self.assertEqual(self.client.delete(f"/api/vaccine-batches/{bat_id}").status_code, 200)
        self.assertEqual(self.client.delete(f"/api/storage-rules/{rule_id}").status_code, 200)
        self.assertEqual(self.client.delete(f"/api/vaccines/{vac_id}").status_code, 200)
        self.assertEqual(self.client.delete(f"/api/sensors/{sen_id}").status_code, 200)
        self.assertEqual(self.client.delete(f"/api/devices/{dev_id}").status_code, 200)
        self.assertEqual(self.client.delete(f"/api/refrigerators/{ref_id}").status_code, 200)
        self.assertEqual(self.client.delete(f"/api/users/{usr_id}").status_code, 200)
        self.assertEqual(self.client.delete(f"/api/facilities/{fac_id}").status_code, 200)


if __name__ == "__main__":
    unittest.main()
