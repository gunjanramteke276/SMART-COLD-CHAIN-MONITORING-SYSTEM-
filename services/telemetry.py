"""
Telemetry ingest, hardware status, excursions, LCD preview and history.

Every reading - from the ESP32, the simulator or the demo buttons - passes
through TelemetryService.ingest so the alert and excursion rules stay in one place.
"""
from datetime import datetime, timedelta

from flask import current_app

from database.models import (
    Alert,
    Device,
    HardwareConfig,
    Refrigerator,
    Telemetry,
    TemperatureExcursion,
    now,
)
from extensions import db
from services.audit import log as audit_log
from services.alerts import AlertService
from services.errors import NotFoundError, ValidationError

RANGE_WINDOWS = {
    "24h": timedelta(hours=24),
    "7d": timedelta(days=7),
    "30d": timedelta(days=30),
}


def _number(value, field, minimum, maximum, decimals):
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        raise ValidationError(f"Field '{field}' must be a number.")
    if parsed != parsed or parsed < minimum or parsed > maximum:
        raise ValidationError(f"Field '{field}' must be between {minimum} and {maximum}.")
    return round(parsed, decimals)


class TelemetryService:
    # ---------------------------------------------------------------- device
    @staticmethod
    def get_default_device() -> Device:
        uid = current_app.config.get("DEFAULT_DEVICE_UID", "ESP32-UNIT-01")
        device = Device.query.filter_by(device_uid=uid).first() or Device.query.first()
        if not device:
            raise NotFoundError("No monitoring device is registered.")
        return device

    @staticmethod
    def get_device(device_id: int | None = None) -> Device:
        if device_id is None:
            return TelemetryService.get_default_device()
        device = db.session.get(Device, device_id)
        if not device:
            raise NotFoundError(f"Device #{device_id} not found.")
        return device

    @staticmethod
    def get_latest(device_id: int) -> Telemetry | None:
        return (
            Telemetry.query.filter_by(device_id=device_id)
            .order_by(Telemetry.recorded_at.desc(), Telemetry.id.desc())
            .first()
        )

    @staticmethod
    def is_device_connected(device: Device) -> bool:
        if not device.last_heartbeat_at:
            return False
        timeout = current_app.config.get("ESP32_HEARTBEAT_TIMEOUT_SEC", 20)
        return (now() - device.last_heartbeat_at).total_seconds() < timeout

    # --------------------------------------------------------- hardware config
    @staticmethod
    def hardware_config() -> dict:
        return {row.key: row.value for row in HardwareConfig.query.all()}

    @staticmethod
    def set_hardware_config(key: str, value: str, commit: bool = True):
        row = db.session.get(HardwareConfig, key)
        if row:
            row.value = str(value)
        else:
            db.session.add(HardwareConfig(key=key, value=str(value)))
        if commit:
            db.session.commit()

    # ----------------------------------------------------------- value helpers
    @staticmethod
    def classify_temperature(temp_c: float, min_c: float, max_c: float) -> str:
        if temp_c > max_c:
            return "High Temperature"
        if temp_c < min_c:
            return "Low Temperature"
        return "Safe"

    @staticmethod
    def buzzer_state(temp_c: float, door_status: str, min_c: float, max_c: float) -> bool:
        return temp_c > max_c or temp_c < min_c or door_status == "Open"

    @staticmethod
    def lcd_preview(latest: Telemetry | dict | None) -> dict:
        if not latest:
            return {"line1": "COLD CHAIN INIT ", "line2": "WAITING SENSORS "}

        if isinstance(latest, dict):
            temp = float(latest.get("temperature", 0.0))
            humidity = float(latest.get("humidity", 0.0))
            buzzer = bool(latest.get("buzzer_active", 0))
            door = latest.get("door_status", "Closed")
        else:
            temp = latest.temperature
            humidity = latest.humidity
            buzzer = latest.buzzer_active
            door = latest.door_status

        line1 = f"T:{temp:.1f}C H:{int(humidity)}%"[:16].ljust(16)
        if buzzer:
            if door == "Open":
                line2 = "ALRT: DOOR OPEN!"
            elif temp > 8.0:
                line2 = "ALRT: HI TEMP!"
            else:
                line2 = "ALRT: LOW TEMP!"
        else:
            line2 = f"ST:SAFE  DR:{'OPN' if door == 'Open' else 'CLS'}"
        return {"line1": line1, "line2": line2[:16].ljust(16)}

    # ----------------------------------------------------------- excursions
    @staticmethod
    def _sync_excursion(device: Device, refrigerator: Refrigerator, row: Telemetry):
        min_c, max_c = refrigerator.target_min_temp, refrigerator.target_max_temp
        temp, stamp = row.temperature, row.recorded_at

        open_excursion = (
            TemperatureExcursion.query.filter_by(
                refrigerator_id=refrigerator.id, device_id=device.id, status="Open"
            )
            .order_by(TemperatureExcursion.id.desc())
            .first()
        )

        if temp > max_c or temp < min_c:
            kind = "HIGH_TEMP" if temp > max_c else "LOW_TEMP"

            if open_excursion and open_excursion.excursion_type == kind:
                open_excursion.duration_minutes = max(
                    0.0, (stamp - open_excursion.started_at).total_seconds() / 60.0
                )
                open_excursion.peak_temp = max(open_excursion.peak_temp or temp, temp)
                open_excursion.min_temp = min(open_excursion.min_temp or temp, temp)
                return open_excursion

            if open_excursion:
                TelemetryService._close_excursion(open_excursion, stamp)

            fresh = TemperatureExcursion(
                refrigerator_id=refrigerator.id,
                device_id=device.id,
                excursion_type=kind,
                severity="Critical",
                started_at=stamp,
                duration_minutes=0.0,
                peak_temp=temp,
                min_temp=temp,
                status="Open",
            )
            db.session.add(fresh)
            db.session.flush()
            return fresh

        if open_excursion:
            TelemetryService._close_excursion(open_excursion, stamp)
        return None

    @staticmethod
    def _close_excursion(excursion: TemperatureExcursion, stamp: datetime):
        excursion.status = "Closed"
        excursion.ended_at = stamp
        excursion.duration_minutes = max(
            0.0, (stamp - excursion.started_at).total_seconds() / 60.0
        )
        AlertService.close_open_alerts_for(excursion.id)

    # --------------------------------------------------------------- ingest
    @staticmethod
    def ingest(
        *,
        temperature,
        humidity=50.0,
        pressure=None,
        door_status="Closed",
        rtc_timestamp=None,
        battery_voltage=None,
        data_source="ESP32_HARDWARE",
        device_uid=None,
    ) -> dict:
        temp = _number(temperature, "temperature", -60.0, 85.0, 2)
        hum = _number(humidity, "humidity", 0.0, 100.0, 1)

        device = (
            Device.query.filter_by(device_uid=device_uid).first()
            if device_uid
            else TelemetryService.get_default_device()
        )
        if not device:
            raise NotFoundError(f"Device '{device_uid}' not found.")
        refrigerator = device.refrigerator
        if not refrigerator:
            raise ValidationError("Device is not linked to a refrigerator.")

        door = str(door_status or "Closed").strip().capitalize()
        if door not in ("Open", "Closed"):
            raise ValidationError("Field 'door_status' must be 'Closed' or 'Open'.")

        bmp_enabled = bool(device.bmp280_enabled)
        parsed_pressure = (
            _number(pressure, "pressure", 300.0, 1200.0, 1)
            if pressure is not None and bmp_enabled
            else None
        )
        parsed_battery = (
            _number(battery_voltage, "battery_voltage", 0.0, 6.0, 2)
            if battery_voltage is not None and device.battery_enabled
            else None
        )

        stamp = now()
        rtc = str(rtc_timestamp).strip() if rtc_timestamp else stamp.strftime("%Y-%m-%d %H:%M:%S")
        if len(rtc) > 32:
            raise ValidationError("Field 'rtc_timestamp' is too long.")

        min_c, max_c = refrigerator.target_min_temp, refrigerator.target_max_temp
        temp_status = TelemetryService.classify_temperature(temp, min_c, max_c)
        buzzer = TelemetryService.buzzer_state(temp, door, min_c, max_c)

        row = Telemetry(
            device_id=device.id,
            refrigerator_id=refrigerator.id,
            recorded_at=stamp,
            rtc_timestamp=rtc,
            temperature=temp,
            humidity=hum,
            pressure=parsed_pressure,
            pressure_enabled=bmp_enabled,
            door_status=door,
            buzzer_active=buzzer,
            temp_status=temp_status,
            battery_voltage=parsed_battery,
            battery_enabled=parsed_battery is not None,
            data_source=data_source,
        )
        db.session.add(row)
        db.session.flush()

        excursion = TelemetryService._sync_excursion(device, refrigerator, row)
        excursion_id = excursion.id if excursion else None
        cooldown = current_app.config.get("ALERT_COOLDOWN_SECONDS", 60)

        if temp > max_c:
            AlertService.create(
                device_id=device.id,
                refrigerator_id=refrigerator.id,
                excursion_id=excursion_id,
                alert_type="HIGH_TEMP",
                severity="Critical",
                message=(
                    f"High Temperature Alert: DS18B20 reads {temp}°C, "
                    f"above the {max_c}°C limit. Buzzer triggered."
                ),
                temperature_at_trigger=temp,
                rtc_timestamp=rtc,
                cooldown_seconds=cooldown,
                commit=False,
            )
        elif temp < min_c:
            AlertService.create(
                device_id=device.id,
                refrigerator_id=refrigerator.id,
                excursion_id=excursion_id,
                alert_type="LOW_TEMP",
                severity="Critical",
                message=(
                    f"Low Temperature Alert: DS18B20 reads {temp}°C, "
                    f"below the {min_c}°C limit. Buzzer triggered."
                ),
                temperature_at_trigger=temp,
                rtc_timestamp=rtc,
                cooldown_seconds=cooldown,
                commit=False,
            )

        if door == "Open":
            AlertService.create(
                device_id=device.id,
                refrigerator_id=refrigerator.id,
                excursion_id=excursion_id,
                alert_type="DOOR_OPEN",
                severity="Warning",
                message=f"Door Sensor Alert: storage lid opened at {rtc}.",
                temperature_at_trigger=temp,
                rtc_timestamp=rtc,
                cooldown_seconds=cooldown,
                commit=False,
            )

        if parsed_battery is not None and parsed_battery < 3.65:
            AlertService.create(
                device_id=device.id,
                refrigerator_id=refrigerator.id,
                alert_type="LOW_BATTERY",
                severity="Warning",
                message=f"Low Battery Alert: supply voltage dropped to {parsed_battery:.2f} V.",
                temperature_at_trigger=temp,
                buzzer_triggered=False,
                rtc_timestamp=rtc,
                cooldown_seconds=300,
                commit=False,
            )

        if data_source == "ESP32_HARDWARE":
            device.last_heartbeat_at = stamp
            TelemetryService.set_hardware_config(
                "last_esp32_heartbeat", stamp.strftime("%Y-%m-%d %H:%M:%S"), commit=False
            )

        db.session.commit()
        return {
            "packet": row.to_dict(),
            "lcd": TelemetryService.lcd_preview(row),
            "buzzer_command": 1 if buzzer else 0,
        }

    # ---------------------------------------------------------- live payload
    @staticmethod
    def live_payload(device_id: int | None = None) -> dict:
        device = TelemetryService.get_device(device_id)
        AlertService.evaluate_device_offline(device)

        latest = TelemetryService.get_latest(device.id)
        rows = (
            Telemetry.query.filter_by(device_id=device.id)
            .order_by(Telemetry.id.desc())
            .limit(20)
            .all()
        )
        history = [row.to_dict() for row in reversed(rows)]

        recent_alerts = [
            alert.to_dict()
            for alert in Alert.query.filter_by(device_id=device.id)
            .order_by(Alert.id.desc())
            .limit(5)
            .all()
        ]
        active_alerts = Alert.query.filter_by(device_id=device.id, acknowledged=False).count()
        connected = TelemetryService.is_device_connected(device)

        from services.risk import RiskService

        return {
            "success": True,
            "latest": latest.to_dict() if latest else None,
            "lcd": TelemetryService.lcd_preview(latest),
            "history": history,
            "recent_alerts": recent_alerts,
            "active_alert_count": active_alerts,
            "risk_assessment": RiskService.evaluate(device, device.refrigerator, latest),
            "hardware_status": {
                "device_uid": device.device_uid,
                "device_name": device.name,
                "esp32_connected": connected,
                "bmp280_enabled": bool(device.bmp280_enabled),
                "battery_enabled": False,
                "data_mode": "LIVE ESP32 HARDWARE" if connected else "SIMULATED SENSORS",
            },
        }

    # -------------------------------------------------------------- history
    @staticmethod
    def history(range_key: str = "24h", device_id: int | None = None) -> dict:
        if range_key not in RANGE_WINDOWS:
            raise ValidationError("range must be '24h', '7d' or '30d'.")

        device = TelemetryService.get_device(device_id)
        cutoff = datetime.now() - RANGE_WINDOWS[range_key]
        rows = (
            Telemetry.query.filter(
                Telemetry.device_id == device.id, Telemetry.recorded_at >= cutoff
            )
            .order_by(Telemetry.recorded_at.asc(), Telemetry.id.asc())
            .all()
        )

        # Keep charts light: cap the number of points.
        if len(rows) > 120:
            step = len(rows) / 120
            rows = [rows[int(i * step)] for i in range(119)] + [rows[-1]]

        label_format = "%H:%M" if range_key == "24h" else "%b %d %H:%M"
        items = [
            {
                "id": row.id,
                "recorded_at": row.recorded_at.strftime("%Y-%m-%d %H:%M:%S"),
                "label": row.recorded_at.strftime(label_format),
                "temperature": row.temperature,
                "humidity": row.humidity,
                "pressure": row.pressure,
                "pressure_enabled": bool(row.pressure_enabled),
                "data_source": row.data_source,
            }
            for row in rows
        ]

        def stats(values):
            clean = [value for value in values if value is not None]
            if not clean:
                return {"min": None, "max": None, "avg": None}
            return {
                "min": round(min(clean), 2),
                "max": round(max(clean), 2),
                "avg": round(sum(clean) / len(clean), 2),
            }

        return {
            "success": True,
            "range": range_key,
            "device_uid": device.device_uid,
            "bmp280_enabled": bool(device.bmp280_enabled),
            "count": len(items),
            "items": items,
            "summary": {
                "temperature": stats([row.temperature for row in rows]),
                "humidity": stats([row.humidity for row in rows]),
                "pressure": stats([row.pressure for row in rows]),
            },
        }

    # ------------------------------------------------------------- simulate
    @staticmethod
    def simulate(door_open: bool | None = None, scenario: str = "normal") -> dict:
        from services.simulator import SimulatedSource

        if scenario not in ("normal", "high", "low"):
            raise ValidationError("temp_scenario must be 'normal', 'high' or 'low'.")

        device = TelemetryService.get_default_device()
        previous = TelemetryService.get_latest(device.id)
        reading = SimulatedSource().generate(
            previous, door_override=door_open, scenario=scenario
        )
        result = TelemetryService.ingest(**reading, data_source="SIMULATED")
        return result["packet"]

    # ---------------------------------------------------------------- BMP280
    @staticmethod
    def toggle_bmp280(enabled: bool, device_id: int | None = None,
                      user_id: int | None = None) -> Device:
        device = TelemetryService.get_device(device_id)
        device.bmp280_enabled = bool(enabled)
        TelemetryService.set_hardware_config("bmp280_enabled", "1" if enabled else "0", commit=False)
        audit_log(
            action="TOGGLE_BMP280",
            entity_type="Device",
            entity_id=device.id,
            user_id=user_id,
            details=f"Pressure sensor {'enabled' if enabled else 'disabled'}.",
            commit=False,
        )
        db.session.commit()
        return device

    # ------------------------------------------------------------- telemetry
    @staticmethod
    def list_readings(device_id: int | None = None, limit: int = 100):
        query = Telemetry.query
        if device_id:
            query = query.filter_by(device_id=device_id)
        return query.order_by(Telemetry.id.desc()).limit(limit).all()

    @staticmethod
    def delete_reading(telemetry_id: int):
        row = db.session.get(Telemetry, telemetry_id)
        if not row:
            raise NotFoundError(f"Reading #{telemetry_id} not found.")
        db.session.delete(row)
        db.session.commit()
