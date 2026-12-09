"""
Telemetry, Hardware Status, Excursion Tracking, and 16x2 LCD Formatting Service.
Single source of truth for DS18B20, AHT20, BMP280 (optional), DS3231 RTC, Door Sensor, and Buzzer logic.
"""
from typing import Protocol
from flask import current_app
from extensions import db
from database.models import (
    Device,
    Refrigerator,
    Sensor,
    Telemetry,
    TemperatureExcursion,
    Alert,
    HardwareConfig,
    current_ts,
)
from services.alert_service import AlertService
from services.audit_service import AuditService
from services.validators import NotFoundError, ValidationError, parse_float


class TelemetryProvider(Protocol):
    """Pluggable sensor source contract (Mock today, ESP32 hardware later)."""

    source_name: str

    def generate_reading(
        self,
        previous: Telemetry | None,
        door_override: bool | None = None,
        temp_scenario: str = "normal",
    ) -> dict:
        """Return normalized temperature, humidity, pressure, battery, door_status, and rtc_timestamp."""

    def backfill_history(self, device: Device, days: int = 30) -> int:
        """Optionally backfill historical readings for the device."""


class TelemetryService:
    _provider: TelemetryProvider | None = None

    @classmethod
    def set_provider(cls, provider: TelemetryProvider | None):
        """Swap the active telemetry provider (e.g. MockTelemetryProvider -> ESP32Provider)."""
        cls._provider = provider

    @classmethod
    def get_provider(cls) -> TelemetryProvider:
        if cls._provider is None:
            from services.esp32_provider import ESP32TelemetryProvider
            cls._provider = ESP32TelemetryProvider()
        return cls._provider

    @staticmethod
    def get_latest_reading(
        device_id: int | None = None,
        refrigerator_id: int | None = None,
    ) -> Telemetry | None:
        query = Telemetry.query
        if device_id is not None:
            query = query.filter_by(device_id=device_id)
        if refrigerator_id is not None:
            query = query.filter_by(refrigerator_id=refrigerator_id)
        return query.order_by(Telemetry.recorded_at.desc(), Telemetry.id.desc()).first()

    @staticmethod
    def get_recent_readings(device_id: int | None = None, limit: int = 30) -> list[Telemetry]:
        query = Telemetry.query
        if device_id is not None:
            query = query.filter_by(device_id=device_id)
        return query.order_by(Telemetry.recorded_at.desc(), Telemetry.id.desc()).limit(limit).all()

    @staticmethod
    def get_telemetry_range(
        device_id: int | None = None,
        cutoff=None,
        descending: bool = False,
        limit: int | None = None,
    ) -> list[Telemetry]:
        query = Telemetry.query
        if device_id is not None:
            query = query.filter_by(device_id=device_id)
        if cutoff is not None:
            query = query.filter(Telemetry.recorded_at >= cutoff)
        order = (
            (Telemetry.recorded_at.desc(), Telemetry.id.desc())
            if descending
            else (Telemetry.recorded_at.asc(), Telemetry.id.asc())
        )
        query = query.order_by(*order)
        if limit is not None:
            query = query.limit(limit)
        return query.all()

    @classmethod
    def record_from_provider(
        cls,
        door_override: bool | None = None,
        temp_scenario: str = "normal",
        device_id: int | None = None,
    ) -> dict | None:
        """Pull one reading from the active TelemetryProvider and ingest it."""
        device = db.session.get(Device, device_id) if device_id else cls.get_default_device()
        if cls.is_esp32_connected(device) and door_override is None and temp_scenario == "normal":
            return None

        provider = cls.get_provider()
        previous = cls.get_latest_reading(device_id=device.id)
        packet = provider.generate_reading(
            previous,
            door_override=door_override,
            temp_scenario=temp_scenario,
        )
        source = getattr(provider, "source_name", "MOCK")
        result = cls.ingest_telemetry(
            **packet,
            data_source=source,
            device_uid=device.device_uid,
        )
        return result["packet"]

    @staticmethod
    def get_default_device() -> Device:
        default_uid = current_app.config.get("DEFAULT_DEVICE_UID", "ESP32-UNIT-01")
        device = Device.query.filter_by(device_uid=default_uid).first()
        if not device:
            device = Device.query.first()
        if not device:
            raise NotFoundError("No monitoring device registered in the database.")
        return device

    @staticmethod
    def get_hardware_config_dict() -> dict:
        rows = HardwareConfig.query.all()
        return {r.key: r.value for r in rows}

    @staticmethod
    def set_hardware_config(key: str, value: str, commit: bool = True):
        cfg = db.session.get(HardwareConfig, key)
        if cfg:
            cfg.value = str(value)
        else:
            db.session.add(HardwareConfig(key=key, value=str(value)))
        if commit:
            db.session.commit()

    @staticmethod
    def classify_temperature(temp_c: float, min_c: float = 2.0, max_c: float = 8.0) -> str:
        if temp_c > max_c:
            return "High Temperature"
        if temp_c < min_c:
            return "Low Temperature"
        return "Safe"

    @staticmethod
    def compute_buzzer_active(temp_c: float, door_status: str, min_c: float = 2.0, max_c: float = 8.0) -> bool:
        return temp_c > max_c or temp_c < min_c or door_status == "Open"

    @staticmethod
    def generate_lcd_preview(latest: dict | Telemetry | None) -> dict:
        if not latest:
            return {"line1": "COLD CHAIN INIT ", "line2": "WAITING SENSORS "}

        if isinstance(latest, Telemetry):
            temp = latest.temperature
            humidity = latest.humidity
            buzzer = latest.buzzer_active
            door_status = latest.door_status
        else:
            temp = latest.get("temperature", 0.0)
            humidity = latest.get("humidity", 0.0)
            buzzer = bool(latest.get("buzzer_active", 0))
            door_status = latest.get("door_status", "Closed")

        t_str = f"T:{temp:.1f}C"
        h_str = f"H:{int(humidity)}%"
        line1 = f"{t_str:<8} {h_str:>7}"[:16]

        if buzzer:
            if door_status == "Open":
                line2 = "ALRT: DOOR OPEN!"[:16]
            elif temp > 8.0:
                line2 = "ALRT: HI TEMP!  "[:16]
            else:
                line2 = "ALRT: LOW TEMP! "[:16]
        else:
            door_short = "CLS" if door_status == "Closed" else "OPN"
            line2 = f"ST:SAFE  DR:{door_short} "[:16]

        return {"line1": line1, "line2": line2}

    @staticmethod
    def is_esp32_connected(device: Device | None = None) -> bool:
        timeout = current_app.config.get("ESP32_HEARTBEAT_TIMEOUT_SEC", 20)
        now = current_ts()
        if device and device.last_heartbeat_at:
            return (now - device.last_heartbeat_at).total_seconds() < timeout

        cfg = db.session.get(HardwareConfig, "last_esp32_heartbeat")
        if cfg and cfg.value:
            try:
                from datetime import datetime
                hb = datetime.strptime(cfg.value, "%Y-%m-%d %H:%M:%S")
                return (now - hb).total_seconds() < timeout
            except ValueError:
                return False
        return False

    @staticmethod
    def toggle_bmp280(enabled: bool, device_id: int | None = None, user_id: int | None = None) -> Device:
        device = db.session.get(Device, device_id) if device_id else TelemetryService.get_default_device()
        if not device:
            raise NotFoundError("Device not found.")

        device.bmp280_enabled = bool(enabled)
        bmp_sensor = Sensor.query.filter_by(device_id=device.id, sensor_type="PRESSURE").first()
        if bmp_sensor:
            bmp_sensor.is_enabled = bool(enabled)
            bmp_sensor.status = "Active" if enabled else "Disabled"

        TelemetryService.set_hardware_config("bmp280_enabled", "1" if enabled else "0", commit=False)
        AuditService.log(
            action="TOGGLE_BMP280",
            entity_type="Device",
            entity_id=device.id,
            user_id=user_id,
            details=f"BMP280 pressure sensor {'enabled' if enabled else 'disabled'}.",
            commit=False,
        )
        db.session.commit()
        return device

    @staticmethod
    def _sync_temperature_excursion(device: Device, refrigerator: Refrigerator, telemetry_row: Telemetry):
        """Open, update, or close active TemperatureExcursion records based on safe thresholds."""
        min_c = refrigerator.target_min_temp
        max_c = refrigerator.target_max_temp
        temp = telemetry_row.temperature
        now = telemetry_row.recorded_at

        open_exc = (
            TemperatureExcursion.query.filter_by(
                refrigerator_id=refrigerator.id, device_id=device.id, status="Open"
            )
            .order_by(TemperatureExcursion.id.desc())
            .first()
        )

        is_high = temp > max_c
        is_low = temp < min_c

        if is_high or is_low:
            exc_type = "HIGH_TEMP" if is_high else "LOW_TEMP"
            if open_exc and open_exc.excursion_type == exc_type:
                open_exc.duration_minutes = max(
                    0.0, (now - open_exc.started_at).total_seconds() / 60.0
                )
                open_exc.peak_temp = max(open_exc.peak_temp or temp, temp)
                open_exc.min_temp = min(open_exc.min_temp or temp, temp)
                return open_exc

            if open_exc and open_exc.excursion_type != exc_type:
                open_exc.status = "Closed"
                open_exc.ended_at = now
                open_exc.duration_minutes = max(
                    0.0, (now - open_exc.started_at).total_seconds() / 60.0
                )

            new_exc = TemperatureExcursion(
                refrigerator_id=refrigerator.id,
                device_id=device.id,
                excursion_type=exc_type,
                severity="Critical",
                started_at=now,
                duration_minutes=0.0,
                peak_temp=temp,
                min_temp=temp,
                status="Open",
                telemetry_start_id=telemetry_row.id,
            )
            db.session.add(new_exc)
            db.session.flush()
            return new_exc

        # Back within safe range: close any open excursion
        if open_exc:
            open_exc.status = "Closed"
            open_exc.ended_at = now
            open_exc.duration_minutes = max(
                0.0, (now - open_exc.started_at).total_seconds() / 60.0
            )
        return None

    @staticmethod
    def ingest_telemetry(
        temperature: float,
        humidity: float = 50.0,
        pressure: float | None = None,
        battery_voltage: float | None = None,
        battery_enabled: bool = False,
        door_status: str = "Closed",
        rtc_timestamp: str | None = None,
        data_source: str = "ESP32_HARDWARE",
        device_uid: str | None = None,
    ) -> dict:
        """Validate, store, and evaluate alerts/excursions for a telemetry reading."""
        temp = round(parse_float(temperature, "temperature", min_val=-60.0, max_val=85.0), 2)
        hum = round(parse_float(humidity, "humidity", min_val=0.0, max_val=100.0), 1)

        if device_uid:
            device = Device.query.filter_by(device_uid=device_uid).first()
            if not device:
                raise NotFoundError(f"Device '{device_uid}' not found.")
        else:
            device = TelemetryService.get_default_device()

        refrigerator = device.refrigerator
        bmp_enabled = bool(device.bmp280_enabled)
        parsed_pressure = None
        if pressure is not None and bmp_enabled:
            parsed_pressure = round(parse_float(pressure, "pressure", min_val=300.0, max_val=1200.0), 1)

        parsed_battery = None
        if battery_enabled and battery_voltage is not None:
            parsed_battery = round(
                parse_float(battery_voltage, "battery_voltage", min_val=0.0, max_val=6.0), 2
            )

        norm_door = str(door_status or "Closed").strip().capitalize()
        if norm_door not in ("Closed", "Open"):
            raise ValidationError("Field 'door_status' must be 'Closed' or 'Open'.")

        now = current_ts()
        rtc_str = str(rtc_timestamp).strip() if rtc_timestamp else now.strftime("%Y-%m-%d %H:%M:%S")
        if not rtc_str or len(rtc_str) > 32:
            raise ValidationError("Field 'rtc_timestamp' is invalid.")

        min_c = refrigerator.target_min_temp if refrigerator else current_app.config.get("SAFE_TEMP_MIN_C", 2.0)
        max_c = refrigerator.target_max_temp if refrigerator else current_app.config.get("SAFE_TEMP_MAX_C", 8.0)

        temp_status = TelemetryService.classify_temperature(temp, min_c, max_c)
        buzzer_active = TelemetryService.compute_buzzer_active(temp, norm_door, min_c, max_c)

        row = Telemetry(
            device_id=device.id,
            refrigerator_id=refrigerator.id,
            recorded_at=now,
            rtc_timestamp=rtc_str,
            temperature=temp,
            humidity=hum,
            pressure=parsed_pressure,
            pressure_enabled=bmp_enabled,
            door_status=norm_door,
            buzzer_active=buzzer_active,
            temp_status=temp_status,
            battery_voltage=parsed_battery,
            battery_enabled=bool(battery_enabled and parsed_battery is not None),
            data_source=data_source,
            created_at=now,
        )
        db.session.add(row)
        db.session.flush()

        excursion = TelemetryService._sync_temperature_excursion(device, refrigerator, row)
        excursion_id = excursion.id if excursion else None

        # Evaluate alerts (preserve immediate alert generation while attaching excursion_id)
        if temp > max_c:
            AlertService.create_alert(
                device_id=device.id,
                refrigerator_id=refrigerator.id,
                excursion_id=excursion_id,
                alert_type="HIGH_TEMP",
                severity="Critical",
                message=f"High Temperature Alert: DS18B20 read {temp}°C (Exceeds {max_c}°C). Buzzer Triggered.",
                temperature_at_trigger=temp,
                buzzer_triggered=True,
                rtc_timestamp=rtc_str,
                commit=False,
            )
        elif temp < min_c:
            AlertService.create_alert(
                device_id=device.id,
                refrigerator_id=refrigerator.id,
                excursion_id=excursion_id,
                alert_type="LOW_TEMP",
                severity="Critical",
                message=f"Low Temperature Alert: DS18B20 read {temp}°C (Below {min_c}°C). Buzzer Triggered.",
                temperature_at_trigger=temp,
                buzzer_triggered=True,
                rtc_timestamp=rtc_str,
                commit=False,
            )

        if norm_door == "Open":
            AlertService.create_alert(
                device_id=device.id,
                refrigerator_id=refrigerator.id,
                excursion_id=excursion_id,
                alert_type="DOOR_OPEN",
                severity="Warning",
                message=f"Door Sensor Alert: Cold storage door opened at {rtc_str}. Buzzer Triggered.",
                temperature_at_trigger=temp,
                buzzer_triggered=True,
                rtc_timestamp=rtc_str,
                commit=False,
            )

        if parsed_battery is not None and parsed_battery < 3.65:
            AlertService.create_alert(
                device_id=device.id,
                refrigerator_id=refrigerator.id,
                excursion_id=excursion_id,
                alert_type="LOW_BATTERY",
                severity="Warning",
                message=f"Low Battery Alert: Supply voltage dropped to {parsed_battery:.2f}V (below 3.65V).",
                temperature_at_trigger=temp,
                buzzer_triggered=False,
                rtc_timestamp=rtc_str,
                cooldown_seconds=300,
                commit=False,
            )

        if data_source == "ESP32_HARDWARE":
            device.last_heartbeat_at = now
            TelemetryService.set_hardware_config(
                "last_esp32_heartbeat", now.strftime("%Y-%m-%d %H:%M:%S"), commit=False
            )

        db.session.commit()
        return {
            "packet": row.to_dict(),
            "lcd": TelemetryService.generate_lcd_preview(row),
            "buzzer_command": 1 if buzzer_active else 0,
        }

    @staticmethod
    def get_live_dashboard_payload(device_id: int | None = None) -> dict:
        device = db.session.get(Device, device_id) if device_id else TelemetryService.get_default_device()
        AlertService.evaluate_device_offline(
            device,
            timeout_seconds=current_app.config.get("ESP32_HEARTBEAT_TIMEOUT_SEC", 20),
        )
        latest = (
            Telemetry.query.filter_by(device_id=device.id).order_by(Telemetry.id.desc()).first()
        )
        history_rows = (
            Telemetry.query.filter_by(device_id=device.id)
            .order_by(Telemetry.id.desc())
            .limit(20)
            .all()
        )
        history = [r.to_dict() for r in reversed(history_rows)]

        recent_alerts = [
            a.to_dict()
            for a in Alert.query.filter_by(device_id=device.id)
            .order_by(Alert.id.desc())
            .limit(5)
            .all()
        ]
        active_alert_count = Alert.query.filter_by(
            device_id=device.id, acknowledged=False
        ).count()

        is_online = TelemetryService.is_esp32_connected(device)
        lcd = TelemetryService.generate_lcd_preview(latest)

        from services.risk_engine import ColdChainRiskEngine
        risk_assessment = ColdChainRiskEngine.evaluate(device, device.refrigerator, latest)

        return {
            "success": True,
            "latest": latest.to_dict() if latest else None,
            "lcd": lcd,
            "history": history,
            "recent_alerts": recent_alerts,
            "active_alert_count": active_alert_count,
            "risk_assessment": risk_assessment,
            "hardware_status": {
                "device_uid": device.device_uid,
                "esp32_connected": is_online,
                "bmp280_enabled": bool(device.bmp280_enabled),
                "battery_enabled": False,
                "data_mode": "LIVE ESP32 HARDWARE" if is_online else "SIMULATED SENSORS (FALLBACK)",
            },
        }

    @staticmethod
    def get_historical_telemetry(range_key: str = "24h", device_id: int | None = None) -> dict:
        from datetime import datetime, timedelta

        range_map = {
            "24h": timedelta(hours=24),
            "7d": timedelta(days=7),
            "30d": timedelta(days=30),
        }
        if range_key not in range_map:
            raise ValidationError("range must be one of '24h', '7d', or '30d'.")

        device = db.session.get(Device, device_id) if device_id else TelemetryService.get_default_device()
        if not device:
            raise NotFoundError("Device not found.")

        provider = TelemetryService.get_provider()
        if hasattr(provider, "backfill_history"):
            provider.backfill_history(device, days=30)

        cutoff = datetime.now() - range_map[range_key]
        rows = TelemetryService.get_telemetry_range(device_id=device.id, cutoff=cutoff, descending=False)

        # Downsample if there are many points so charts stay responsive
        max_points = 120
        if len(rows) > max_points:
            step = len(rows) / max_points
            rows = [rows[int(i * step)] for i in range(max_points - 1)] + [rows[-1]]

        label_fmt = "%H:%M" if range_key == "24h" else "%b %d %H:%M"
        items = [
            {
                "id": r.id,
                "recorded_at": r.recorded_at.strftime("%Y-%m-%d %H:%M:%S"),
                "label": r.recorded_at.strftime(label_fmt),
                "temperature": r.temperature,
                "humidity": r.humidity,
                "pressure": r.pressure,
                "pressure_enabled": bool(r.pressure_enabled),
                "data_source": r.data_source,
            }
            for r in rows
        ]

        temps = [r.temperature for r in rows if r.temperature is not None]
        hums = [r.humidity for r in rows if r.humidity is not None]
        press = [r.pressure for r in rows if r.pressure is not None]

        def _stats(vals):
            if not vals:
                return {"min": None, "max": None, "avg": None}
            return {
                "min": round(min(vals), 2),
                "max": round(max(vals), 2),
                "avg": round(sum(vals) / len(vals), 2),
            }

        return {
            "success": True,
            "range": range_key,
            "device_uid": device.device_uid,
            "bmp280_enabled": bool(device.bmp280_enabled),
            "count": len(items),
            "items": items,
            "summary": {
                "temperature": _stats(temps),
                "humidity": _stats(hums),
                "pressure": _stats(press),
            },
        }
