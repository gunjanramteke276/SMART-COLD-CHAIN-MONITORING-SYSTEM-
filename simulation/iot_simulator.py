"""
Hardware Telemetry Simulator & Gateway Adapter
Restricted strictly to project hardware sensors:
- DS18B20: Temperature (°C), Safe Range 2°C – 8°C
- AHT20: Relative Humidity (%)
- BMP280: Barometric Pressure (hPa) [Optional/Toggleable]
- DS3231: Real-Time Clock (Date & Time)
- Door Sensor: Reed Switch / Magnetic Switch ('Closed' / 'Open')
- Buzzer: Active indicator for High Temp (>8°C), Low Temp (<2°C), or Door Open
- 16x2 LCD: Formats Line 1 and Line 2 for physical LCD display emulation
- Battery Sensing Circuit: Disabled until physical circuit is wired and tested
"""
import random
from datetime import datetime
from database.models import Telemetry
from services.telemetry_service import TelemetryService


class HardwareManager:
    """Simulated sensor packet generator delegating persistence to TelemetryService."""

    def get_config(self):
        return TelemetryService.get_hardware_config_dict()

    def set_config(self, key, value):
        TelemetryService.set_hardware_config(key, value)

    def generate_simulated_packet(self, door_override=None, temp_scenario="normal"):
        """
        Generates simulated readings clearly tagged as 'SIMULATED'.
        Mimics physical DS18B20, AHT20, BMP280, DS3231 RTC, and Door Sensor.
        """
        device = TelemetryService.get_default_device()
        last = Telemetry.query.filter_by(device_id=device.id).order_by(Telemetry.id.desc()).first()

        last_temp = last.temperature if last else 4.5
        last_humidity = last.humidity if last else 58.0
        last_pressure = last.pressure if (last and last.pressure is not None) else 1013.2

        if temp_scenario == "high":
            temp = round(last_temp + random.uniform(0.5, 1.2), 2)
        elif temp_scenario == "low":
            temp = round(last_temp - random.uniform(0.5, 1.2), 2)
        elif temp_scenario == "normal":
            temp = round(last_temp + random.uniform(-0.15, 0.20), 2)
        else:
            raise ValueError(f"Unsupported temp_scenario: '{temp_scenario}'")

        temp = max(-5.0, min(25.0, temp))
        humidity = round(max(30.0, min(95.0, last_humidity + random.uniform(-0.8, 0.8))), 1)
        pressure = round(last_pressure + random.uniform(-0.3, 0.3), 1) if device.bmp280_enabled else None

        door_status = "Open" if door_override else "Closed"
        rtc_timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        result = TelemetryService.ingest_telemetry(
            temperature=temp,
            humidity=humidity,
            pressure=pressure,
            door_status=door_status,
            rtc_timestamp=rtc_timestamp,
            data_source="SIMULATED",
            device_uid=device.device_uid,
        )
        return result["packet"]

    def generate_lcd_preview(self, latest):
        return TelemetryService.generate_lcd_preview(latest)


hardware_manager = HardwareManager()
