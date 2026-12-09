"""Baseline demo data for the cold chain system."""
import random
from datetime import date, datetime, timedelta

from database.models import (
    Alert,
    Device,
    Facility,
    HardwareConfig,
    Refrigerator,
    Telemetry,
    TemperatureExcursion,
    User,
    Vaccine,
    VaccineBatch,
    VaccineStorageRule,
)
from extensions import db


def seed_default_data():
    """Create the demo records once, then leave the database alone."""
    if Facility.query.count() == 0:
        db.session.add_all([
            Facility(code="FAC-SUB-01", name="Sub-Centre Clinic", facility_type="Sub-Centre",
                     district="Bilaspur", state="Chhattisgarh"),
            Facility(code="FAC-PHC-01", name="Primary Health Centre", facility_type="PHC",
                     district="Bilaspur", state="Chhattisgarh"),
            Facility(code="FAC-DEPOT-01", name="District Health Depot", facility_type="District Depot",
                     district="Bilaspur", state="Chhattisgarh"),
        ])
        db.session.commit()

    facilities = {facility.name: facility for facility in Facility.query.all()}
    primary = facilities.get("Primary Health Centre") or next(iter(facilities.values()))

    if User.query.count() == 0:
        staff = [
            ("operator_anita", "anita@coldchain.local", "Anita Sharma", "Cold Chain Handler",
             "Sub-Centre Clinic"),
            ("phc_staff_rajesh", "rajesh@coldchain.local", "Dr. Rajesh Patel", "Medical Officer",
             "Primary Health Centre"),
            ("health_admin", "admin@coldchain.local", "Dr. Sunita Rao", "Health Authority",
             "District Health Depot"),
        ]
        for username, email, full_name, role, facility_name in staff:
            facility = facilities.get(facility_name)
            user = User(
                username=username,
                email=email,
                full_name=full_name,
                role=role,
                facility_id=facility.id if facility else None,
            )
            user.set_password("password123")
            db.session.add(user)
        db.session.commit()

    refrigerator = Refrigerator.query.first()
    if not refrigerator:
        refrigerator = Refrigerator(
            unit_code="ILR-001",
            name="Primary Vaccine Cold Unit",
            model_type="Ice-Lined Refrigerator",
            facility_id=primary.id,
            target_min_temp=2.0,
            target_max_temp=8.0,
            capacity_liters=60.0,
            status="Active",
        )
        db.session.add(refrigerator)
        db.session.commit()

    device = Device.query.first()
    if not device:
        device = Device(
            device_uid="ESP32-UNIT-01",
            name="ESP32 Cold Chain Unit",
            refrigerator_id=refrigerator.id,
            bmp280_enabled=True,
        )
        db.session.add(device)
        db.session.commit()

    if HardwareConfig.query.count() == 0:
        db.session.add_all([
            HardwareConfig(key="bmp280_enabled", value="1"),
            HardwareConfig(key="battery_enabled", value="0"),
            HardwareConfig(key="device_name", value=device.name),
        ])
        db.session.commit()

    if Vaccine.query.count() == 0:
        vaccines = [
            Vaccine(code="VAC-BCG", name="BCG Vaccine (Freeze-dried)",
                    manufacturer="Serum Institute of India", antigen_type="Live attenuated",
                    heat_sensitivity="Moderate", freeze_sensitivity=False,
                    description="Bacillus Calmette-Guerin tuberculosis vaccine."),
            Vaccine(code="VAC-OPV", name="Bivalent Oral Polio (bOPV)",
                    manufacturer="Haffkine Bio", antigen_type="Live attenuated",
                    heat_sensitivity="High", freeze_sensitivity=False,
                    description="Heat-sensitive oral polio vaccine."),
            Vaccine(code="VAC-PENTA", name="Pentavalent (DTwP-HepB-Hib)",
                    manufacturer="Biological E", antigen_type="Inactivated / Conjugated",
                    heat_sensitivity="Low", freeze_sensitivity=True,
                    description="Freeze-sensitive combination childhood vaccine."),
        ]
        db.session.add_all(vaccines)
        db.session.flush()

        for vaccine in vaccines:
            db.session.add(VaccineStorageRule(
                vaccine_id=vaccine.id,
                min_temp_c=2.0,
                max_temp_c=8.0,
                critical_low_c=0.0,
                critical_high_c=10.0,
                max_excursion_minutes=30,
                notes="WHO 2-8 C cold chain corridor.",
            ))

        db.session.add_all([
            VaccineBatch(
                batch_number="BCG-2026-01",
                vaccine_id=vaccines[0].id,
                refrigerator_id=refrigerator.id,
                doses_initial=500,
                doses_remaining=420,
                manufactured_date=date(2026, 6, 1),
                expiry_date=date(2027, 6, 1),
            ),
            VaccineBatch(
                batch_number="PENTA-2026-04",
                vaccine_id=vaccines[2].id,
                refrigerator_id=refrigerator.id,
                doses_initial=300,
                doses_remaining=280,
                manufactured_date=date(2026, 8, 15),
                expiry_date=date(2027, 8, 15),
            ),
        ])
        db.session.commit()

    if Telemetry.query.count() == 0:
        stamp = datetime.now()
        randomizer = random.Random(3)
        rows = []
        for minutes_ago in range(30, -10, -2):
            recorded = stamp - timedelta(minutes=minutes_ago)
            temperature = round(4.5 + randomizer.uniform(-0.5, 0.7), 2)
            rows.append(Telemetry(
                device_id=device.id,
                refrigerator_id=refrigerator.id,
                recorded_at=recorded,
                rtc_timestamp=recorded.strftime("%Y-%m-%d %H:%M:%S"),
                temperature=temperature,
                humidity=round(58.0 + randomizer.uniform(-2.5, 2.5), 1),
                pressure=round(1013.2 + randomizer.uniform(-1.5, 1.5), 1),
                pressure_enabled=True,
                door_status="Closed",
                buzzer_active=False,
                temp_status="Safe",
                data_source="SIMULATED",
            ))
        db.session.add_all(rows)
        db.session.commit()

    if Alert.query.count() == 0:
        stamp = datetime.now()
        excursion = TemperatureExcursion(
            refrigerator_id=refrigerator.id,
            device_id=device.id,
            excursion_type="HIGH_TEMP",
            severity="Critical",
            started_at=stamp - timedelta(hours=2),
            ended_at=stamp - timedelta(hours=1, minutes=50),
            duration_minutes=10.0,
            peak_temp=8.2,
            min_temp=8.2,
            status="Closed",
        )
        db.session.add(excursion)
        db.session.flush()

        db.session.add_all([
            Alert(
                device_id=device.id,
                refrigerator_id=refrigerator.id,
                alert_type="DOOR_OPEN",
                severity="Warning",
                message="Door Sensor Alert: storage lid opened.",
                temperature_at_trigger=5.4,
                buzzer_triggered=True,
                triggered_at=stamp - timedelta(minutes=18),
                rtc_timestamp=(stamp - timedelta(minutes=18)).strftime("%Y-%m-%d %H:%M:%S"),
                acknowledged=True,
                acknowledged_at=stamp - timedelta(minutes=15),
            ),
            Alert(
                device_id=device.id,
                refrigerator_id=refrigerator.id,
                excursion_id=excursion.id,
                alert_type="HIGH_TEMP",
                severity="Critical",
                message="High Temperature Alert: DS18B20 read 8.2°C, above the 8.0°C limit.",
                temperature_at_trigger=8.2,
                buzzer_triggered=True,
                triggered_at=stamp - timedelta(hours=2),
                rtc_timestamp=(stamp - timedelta(hours=2)).strftime("%Y-%m-%d %H:%M:%S"),
                acknowledged=True,
                acknowledged_at=stamp - timedelta(hours=1, minutes=45),
            ),
        ])
        db.session.commit()
