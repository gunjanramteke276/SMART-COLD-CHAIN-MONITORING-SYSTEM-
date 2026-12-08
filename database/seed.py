"""
Idempotent seed helper for fresh database setups (after migrations or in tests).
"""
from datetime import datetime, timedelta, date
import random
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
    HardwareConfig,
)


def seed_default_data():
    """Populate baseline records only if core tables are empty."""
    if Facility.query.count() == 0:
        facilities = [
            Facility(
                code="FAC-SUB-01",
                name="Sub-Centre Clinic",
                facility_type="Sub-Centre",
                district="Bilaspur",
                state="Chhattisgarh",
            ),
            Facility(
                code="FAC-PHC-01",
                name="Primary Health Centre",
                facility_type="PHC",
                district="Bilaspur",
                state="Chhattisgarh",
            ),
            Facility(
                code="FAC-DEPOT-01",
                name="District Health Depot",
                facility_type="District Depot",
                district="Bilaspur",
                state="Chhattisgarh",
            ),
        ]
        db.session.add_all(facilities)
        db.session.flush()
    else:
        facilities = Facility.query.all()

    fac_by_name = {f.name: f for f in facilities}
    default_fac = fac_by_name.get("Primary Health Centre") or facilities[0]

    if User.query.count() == 0:
        u1 = User(
            username="operator_anita",
            email="anita@coldchain.local",
            full_name="Anita Sharma",
            role="Cold Chain Handler",
            facility_id=fac_by_name.get("Sub-Centre Clinic", default_fac).id,
            facility_name="Sub-Centre Clinic",
        )
        u1.set_password("password123")

        u2 = User(
            username="phc_staff_rajesh",
            email="rajesh@coldchain.local",
            full_name="Dr. Rajesh Patel",
            role="Medical Officer",
            facility_id=fac_by_name.get("Primary Health Centre", default_fac).id,
            facility_name="Primary Health Centre",
        )
        u2.set_password("password123")

        u3 = User(
            username="health_admin",
            email="admin@coldchain.local",
            full_name="Dr. Sunita Rao",
            role="Health Authority",
            facility_id=fac_by_name.get("District Health Depot", default_fac).id,
            facility_name="District Health Depot",
        )
        u3.set_password("password123")

        db.session.add_all([u1, u2, u3])
        db.session.flush()

    if Refrigerator.query.count() == 0:
        refrig = Refrigerator(
            unit_code="ILR-001",
            name="Primary Vaccine Cold Unit",
            model_type="Ice-Lined Refrigerator",
            facility_id=default_fac.id,
            target_min_temp=2.0,
            target_max_temp=8.0,
            capacity_liters=60.0,
            status="Active",
        )
        db.session.add(refrig)
        db.session.flush()
    else:
        refrig = Refrigerator.query.first()

    if Device.query.count() == 0:
        device = Device(
            device_uid="ESP32-UNIT-01",
            name="ESP32 Smart Cold Chain Unit",
            firmware_version="v1.4.0-esp32-core",
            refrigerator_id=refrig.id,
            bmp280_enabled=True,
            battery_enabled=False,
            is_active=True,
        )
        db.session.add(device)
        db.session.flush()
    else:
        device = Device.query.first()

    if Sensor.query.count() == 0:
        sensors = [
            Sensor(
                device_id=device.id,
                sensor_code="SEN-DS18B20-01",
                sensor_type="TEMPERATURE",
                hardware_model="DS18B20",
                interface_bus="1-Wire GPIO 4",
                unit="°C",
                is_enabled=True,
                status="Active",
            ),
            Sensor(
                device_id=device.id,
                sensor_code="SEN-AHT20-01",
                sensor_type="HUMIDITY",
                hardware_model="AHT20",
                interface_bus="I2C 0x38",
                unit="%",
                is_enabled=True,
                status="Active",
            ),
            Sensor(
                device_id=device.id,
                sensor_code="SEN-BMP280-01",
                sensor_type="PRESSURE",
                hardware_model="BMP280",
                interface_bus="I2C 0x76",
                unit="hPa",
                is_enabled=device.bmp280_enabled,
                status="Active" if device.bmp280_enabled else "Disabled",
            ),
            Sensor(
                device_id=device.id,
                sensor_code="SEN-DS3231-01",
                sensor_type="RTC",
                hardware_model="DS3231",
                interface_bus="I2C 0x68",
                unit="datetime",
                is_enabled=True,
                status="Active",
            ),
            Sensor(
                device_id=device.id,
                sensor_code="SEN-DOOR-01",
                sensor_type="DOOR",
                hardware_model="Magnetic Reed Switch",
                interface_bus="GPIO 14",
                unit="state",
                is_enabled=True,
                status="Active",
            ),
            Sensor(
                device_id=device.id,
                sensor_code="SEN-BAT-01",
                sensor_type="BATTERY",
                hardware_model="Voltage Divider",
                interface_bus="ADC1_CH0 GPIO 36",
                unit="V",
                is_enabled=False,
                status="Disabled",
            ),
        ]
        db.session.add_all(sensors)
        db.session.flush()

    if HardwareConfig.query.count() == 0:
        configs = [
            HardwareConfig(key="bmp280_enabled", value="1" if device.bmp280_enabled else "0"),
            HardwareConfig(key="battery_enabled", value="0"),
            HardwareConfig(key="device_name", value=device.name),
            HardwareConfig(key="device_firmware", value=device.firmware_version),
            HardwareConfig(key="last_esp32_heartbeat", value=""),
            HardwareConfig(key="esp32_connected", value="0"),
        ]
        db.session.add_all(configs)

    if Vaccine.query.count() == 0:
        vaccines = [
            Vaccine(
                code="VAC-BCG",
                name="BCG Vaccine (Freeze-dried)",
                manufacturer="Serum Institute of India",
                antigen_type="Live attenuated",
                heat_sensitivity="Moderate",
                freeze_sensitivity=False,
                description="Bacillus Calmette-Guérin tuberculosis vaccine.",
            ),
            Vaccine(
                code="VAC-OPV",
                name="Bivalent Oral Polio (bOPV)",
                manufacturer="Haffkine Bio",
                antigen_type="Live attenuated",
                heat_sensitivity="High",
                freeze_sensitivity=False,
                description="Heat-sensitive oral polio vaccine.",
            ),
            Vaccine(
                code="VAC-PENTA",
                name="Pentavalent (DTwP-HepB-Hib)",
                manufacturer="Biological E",
                antigen_type="Inactivated / Conjugated",
                heat_sensitivity="Low",
                freeze_sensitivity=True,
                description="Freeze-sensitive combination childhood vaccine.",
            ),
        ]
        db.session.add_all(vaccines)
        db.session.flush()

        for v in vaccines:
            rule = VaccineStorageRule(
                vaccine_id=v.id,
                min_temp_c=2.0,
                max_temp_c=8.0,
                critical_low_c=0.0,
                critical_high_c=10.0,
                max_excursion_minutes=30,
                min_humidity_pct=30.0,
                max_humidity_pct=75.0,
                notes="Standard WHO 2°C–8°C cold chain storage corridor.",
            )
            db.session.add(rule)

        batches = [
            VaccineBatch(
                batch_number="BCG-2026-01",
                vaccine_id=vaccines[0].id,
                refrigerator_id=refrig.id,
                doses_initial=500,
                doses_remaining=420,
                manufactured_date=date(2026, 6, 1),
                expiry_date=date(2027, 6, 1),
                status="In Storage",
            ),
            VaccineBatch(
                batch_number="PENTA-2026-04",
                vaccine_id=vaccines[2].id,
                refrigerator_id=refrig.id,
                doses_initial=300,
                doses_remaining=280,
                manufactured_date=date(2026, 8, 15),
                expiry_date=date(2027, 8, 15),
                status="In Storage",
            ),
        ]
        db.session.add_all(batches)
        db.session.flush()

    if Telemetry.query.count() == 0:
        now = datetime.now()
        base_temp = 4.5
        rows = []
        for i in range(30, -1, -2):
            t = now - timedelta(minutes=i)
            temp = round(base_temp + random.uniform(-0.5, 0.7), 2)
            hum = round(58.0 + random.uniform(-2.5, 2.5), 1)
            pres = round(1013.25 + random.uniform(-1.5, 1.5), 1)
            rows.append(
                Telemetry(
                    device_id=device.id,
                    refrigerator_id=refrig.id,
                    recorded_at=t,
                    rtc_timestamp=t.strftime("%Y-%m-%d %H:%M:%S"),
                    temperature=temp,
                    humidity=hum,
                    pressure=pres,
                    pressure_enabled=device.bmp280_enabled,
                    door_status="Closed",
                    buzzer_active=False,
                    temp_status="Safe",
                    battery_voltage=None,
                    battery_enabled=False,
                    data_source="SIMULATED",
                    created_at=t,
                )
            )
        db.session.add_all(rows)
        db.session.flush()

    if Alert.query.count() == 0:
        now = datetime.now()
        exc = TemperatureExcursion(
            refrigerator_id=refrig.id,
            device_id=device.id,
            excursion_type="HIGH_TEMP",
            severity="Critical",
            started_at=now - timedelta(hours=2),
            ended_at=now - timedelta(hours=1, minutes=50),
            duration_minutes=10.0,
            peak_temp=8.2,
            min_temp=8.2,
            status="Closed",
        )
        db.session.add(exc)
        db.session.flush()

        a1 = Alert(
            device_id=device.id,
            refrigerator_id=refrig.id,
            alert_type="DOOR_OPEN",
            severity="Warning",
            message="Storage lid opened. Door sensor active.",
            temperature_at_trigger=5.4,
            buzzer_triggered=True,
            triggered_at=now - timedelta(minutes=18),
            rtc_timestamp=(now - timedelta(minutes=18)).strftime("%Y-%m-%d %H:%M:%S"),
            acknowledged=True,
        )
        a2 = Alert(
            device_id=device.id,
            refrigerator_id=refrig.id,
            excursion_id=exc.id,
            alert_type="HIGH_TEMP",
            severity="Critical",
            message="DS18B20 Excursion: Temperature breached 8.0°C threshold (8.2°C). Buzzer triggered.",
            temperature_at_trigger=8.2,
            buzzer_triggered=True,
            triggered_at=now - timedelta(hours=2),
            rtc_timestamp=(now - timedelta(hours=2)).strftime("%Y-%m-%d %H:%M:%S"),
            acknowledged=True,
        )
        db.session.add_all([a1, a2])

    db.session.commit()
