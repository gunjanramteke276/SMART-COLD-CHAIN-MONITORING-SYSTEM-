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
        """Delegate simulated packet generation to the single TelemetryService."""
        if temp_scenario not in ("normal", "high", "low"):
            raise ValueError(f"Unsupported temp_scenario: '{temp_scenario}'")
        return TelemetryService.record_from_provider(
            door_override=door_override,
            temp_scenario=temp_scenario,
        )

    def generate_lcd_preview(self, latest):
        return TelemetryService.generate_lcd_preview(latest)


hardware_manager = HardwareManager()
