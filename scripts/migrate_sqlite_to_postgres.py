"""
Data Migration Script: Legacy SQLite (coldchain.db) -> PostgreSQL / SQLAlchemy Target.
Preserves all existing users, telemetry readings, alerts, and hardware_config records
while populating the normalized 14-table relational schema.

Usage:
    python -m scripts.migrate_sqlite_to_postgres --source coldchain.db --target postgresql+psycopg2://postgres:postgres@localhost:5432/coldchain_db
"""
import argparse
import os
import sqlite3
from datetime import datetime
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from config import BaseConfig
from extensions import db
from database.models import (
    Facility,
    User,
    Refrigerator,
    Device,
    Sensor,
    Telemetry,
    Alert,
    HardwareConfig,
    Vaccine,
    VaccineStorageRule,
    VaccineBatch,
)


def _parse_ts(val: str | None) -> datetime:
    if not val:
        return datetime.now()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(str(val).strip(), fmt)
        except ValueError:
            continue
    return datetime.now()


def migrate_data(source_sqlite: str, target_uri: str) -> dict:
    if not os.path.exists(source_sqlite):
        raise FileNotFoundError(f"Source SQLite file not found: {source_sqlite}")

    src_conn = sqlite3.connect(source_sqlite)
    src_conn.row_factory = sqlite3.Row
    src_cur = src_conn.cursor()

    engine = create_engine(target_uri, pool_pre_ping=True)
    db.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()

    try:
        # 1. Read source tables
        src_configs = {
            r["key"]: r["value"]
            for r in src_cur.execute("SELECT key, value FROM hardware_config").fetchall()
        }
        src_users = src_cur.execute("SELECT * FROM users ORDER BY id ASC").fetchall()
        src_telemetry = src_cur.execute("SELECT * FROM telemetry ORDER BY id ASC").fetchall()
        src_alerts = src_cur.execute("SELECT * FROM alerts ORDER BY id ASC").fetchall()

        # 2. Migrate hardware_config
        for k, v in src_configs.items():
            existing_cfg = session.get(HardwareConfig, k)
            if existing_cfg:
                existing_cfg.value = v
            else:
                session.add(HardwareConfig(key=k, value=v))
        session.flush()

        # 3. Ensure Facilities exist for all legacy user facilities
        fac_map = {}
        default_facilities = [
            ("FAC-SUB-01", "Sub-Centre Clinic", "Sub-Centre"),
            ("FAC-PHC-01", "Primary Health Centre", "PHC"),
            ("FAC-DEPOT-01", "District Health Depot", "District Depot"),
        ]
        for idx, (code, name, ftype) in enumerate(default_facilities, start=1):
            fac = session.query(Facility).filter_by(name=name).first()
            if not fac:
                fac = Facility(code=code, name=name, facility_type=ftype)
                session.add(fac)
                session.flush()
            fac_map[name] = fac

        for row in src_users:
            fname = row["facility"]
            if fname not in fac_map:
                fac = session.query(Facility).filter_by(name=fname).first()
                if not fac:
                    fac = Facility(
                        code=f"FAC-MIG-{len(fac_map)+1:03d}",
                        name=fname,
                        facility_type="Health Facility",
                    )
                    session.add(fac)
                    session.flush()
                fac_map[fname] = fac

        primary_fac = fac_map.get("Primary Health Centre") or next(iter(fac_map.values()))

        # 4. Migrate Users (preserving IDs & hashing legacy plaintext passwords)
        migrated_users = 0
        for row in src_users:
            existing = session.get(User, row["id"])
            if not existing:
                u = User(
                    id=row["id"],
                    username=row["username"],
                    email=row["email"].lower(),
                    full_name=row["full_name"],
                    role=row["role"],
                    facility_id=fac_map[row["facility"]].id,
                    facility_name=row["facility"],
                    created_at=_parse_ts(row["created_at"]),
                )
                u.set_password(row["password"])
                session.add(u)
                migrated_users += 1
        session.flush()

        # 5. Ensure Refrigerator, Device, and Sensors exist
        refrig = session.query(Refrigerator).filter_by(unit_code="ILR-001").first()
        if not refrig:
            refrig = Refrigerator(
                unit_code="ILR-001",
                name="Primary Vaccine Cold Unit",
                model_type="Ice-Lined Refrigerator",
                facility_id=primary_fac.id,
                target_min_temp=2.0,
                target_max_temp=8.0,
            )
            session.add(refrig)
            session.flush()

        bmp_enabled = src_configs.get("bmp280_enabled", "1") == "1"
        battery_enabled = src_configs.get("battery_enabled", "0") == "1"
        last_hb = src_configs.get("last_esp32_heartbeat", "")

        device = session.query(Device).filter_by(device_uid="ESP32-UNIT-01").first()
        if not device:
            device = Device(
                device_uid="ESP32-UNIT-01",
                name=src_configs.get("device_name", "ESP32 Smart Cold Chain Unit"),
                firmware_version=src_configs.get("device_firmware", "v1.4.0-esp32-core"),
                refrigerator_id=refrig.id,
                bmp280_enabled=bmp_enabled,
                battery_enabled=battery_enabled,
                last_heartbeat_at=_parse_ts(last_hb) if last_hb else None,
            )
            session.add(device)
            session.flush()

        if session.query(Sensor).filter_by(device_id=device.id).count() == 0:
            sensor_defs = [
                ("SEN-DS18B20-01", "TEMPERATURE", "DS18B20", "1-Wire GPIO 4", "°C", True),
                ("SEN-AHT20-01", "HUMIDITY", "AHT20", "I2C 0x38", "%", True),
                ("SEN-BMP280-01", "PRESSURE", "BMP280", "I2C 0x76", "hPa", bmp_enabled),
                ("SEN-DS3231-01", "RTC", "DS3231", "I2C 0x68", "datetime", True),
                ("SEN-DOOR-01", "DOOR", "Magnetic Reed Switch", "GPIO 14", "state", True),
                ("SEN-BAT-01", "BATTERY", "Voltage Divider", "ADC1_CH0 GPIO 36", "V", False),
            ]
            for scode, stype, model, bus, unit, enabled in sensor_defs:
                session.add(
                    Sensor(
                        device_id=device.id,
                        sensor_code=scode,
                        sensor_type=stype,
                        hardware_model=model,
                        interface_bus=bus,
                        unit=unit,
                        is_enabled=enabled,
                        status="Active" if enabled else "Disabled",
                    )
                )
            session.flush()

        # 6. Migrate Telemetry (preserving exact IDs and fields)
        migrated_telemetry = 0
        for row in src_telemetry:
            if not session.get(Telemetry, row["id"]):
                session.add(
                    Telemetry(
                        id=row["id"],
                        device_id=device.id,
                        refrigerator_id=refrig.id,
                        recorded_at=_parse_ts(row["timestamp"]),
                        rtc_timestamp=row["rtc_timestamp"],
                        temperature=row["temperature"],
                        humidity=row["humidity"],
                        pressure=row["pressure"],
                        pressure_enabled=bool(row["pressure_enabled"]),
                        door_status=row["door_status"],
                        buzzer_active=bool(row["buzzer_active"]),
                        temp_status=row["temp_status"],
                        battery_voltage=row["battery_voltage"],
                        battery_enabled=bool(row["battery_enabled"]),
                        data_source=row["data_source"] or "SIMULATED",
                        created_at=_parse_ts(row["timestamp"]),
                    )
                )
                migrated_telemetry += 1
        session.flush()

        # 7. Migrate Alerts (preserving exact IDs and fields)
        migrated_alerts = 0
        for row in src_alerts:
            if not session.get(Alert, row["id"]):
                session.add(
                    Alert(
                        id=row["id"],
                        device_id=device.id,
                        refrigerator_id=refrig.id,
                        alert_type=row["alert_type"],
                        severity=row["severity"],
                        message=row["message"],
                        temperature_at_trigger=row["temperature_at_trigger"],
                        buzzer_triggered=bool(row["buzzer_triggered"]),
                        triggered_at=_parse_ts(row["timestamp"]),
                        rtc_timestamp=row["rtc_timestamp"],
                        acknowledged=bool(row["acknowledged"]),
                        resolved=bool(row["acknowledged"]),
                        created_at=_parse_ts(row["timestamp"]),
                    )
                )
                migrated_alerts += 1
        session.flush()

        # 8. Seed baseline Vaccine catalog if absent
        if session.query(Vaccine).count() == 0:
            v1 = Vaccine(code="VAC-BCG", name="BCG Vaccine", manufacturer="Serum Institute of India", freeze_sensitivity=False)
            v2 = Vaccine(code="VAC-PENTA", name="Pentavalent Vaccine", manufacturer="Biological E", freeze_sensitivity=True)
            session.add_all([v1, v2])
            session.flush()
            for v in (v1, v2):
                session.add(VaccineStorageRule(vaccine_id=v.id, min_temp_c=2.0, max_temp_c=8.0))
            session.add(
                VaccineBatch(
                    batch_number="BCG-2026-01",
                    vaccine_id=v1.id,
                    refrigerator_id=refrig.id,
                    doses_initial=500,
                    doses_remaining=420,
                    expiry_date=datetime(2027, 6, 1).date(),
                )
            )

        session.commit()

        # 9. Reset PostgreSQL serial sequences if targeting PostgreSQL
        if engine.dialect.name == "postgresql":
            for tbl in (
                "facilities",
                "users",
                "refrigerators",
                "devices",
                "sensors",
                "telemetry",
                "alerts",
                "vaccines",
                "vaccine_storage_rules",
                "vaccine_batches",
            ):
                session.execute(
                    text(
                        f"SELECT setval(pg_get_serial_sequence('{tbl}', 'id'), COALESCE((SELECT MAX(id) FROM {tbl}), 1), true)"
                    )
                )
            session.commit()

        return {
            "source_counts": {
                "users": len(src_users),
                "telemetry": len(src_telemetry),
                "alerts": len(src_alerts),
                "hardware_config": len(src_configs),
            },
            "migrated_new_rows": {
                "users": migrated_users,
                "telemetry": migrated_telemetry,
                "alerts": migrated_alerts,
            },
            "target_totals": {
                "facilities": session.query(Facility).count(),
                "users": session.query(User).count(),
                "refrigerators": session.query(Refrigerator).count(),
                "devices": session.query(Device).count(),
                "sensors": session.query(Sensor).count(),
                "telemetry": session.query(Telemetry).count(),
                "alerts": session.query(Alert).count(),
                "hardware_config": session.query(HardwareConfig).count(),
                "vaccines": session.query(Vaccine).count(),
                "vaccine_storage_rules": session.query(VaccineStorageRule).count(),
                "vaccine_batches": session.query(VaccineBatch).count(),
            },
        }
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
        engine.dispose()
        src_conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Migrate legacy SQLite coldchain.db to PostgreSQL/SQLAlchemy target.")
    parser.add_argument("--source", default=BaseConfig.LEGACY_SQLITE_PATH, help="Path to source SQLite DB")
    parser.add_argument("--target", default=BaseConfig.SQLALCHEMY_DATABASE_URI, help="Target SQLAlchemy DB URI")
    args = parser.parse_args()

    summary = migrate_data(args.source, args.target)
    print("Migration completed successfully:")
    print(summary)
