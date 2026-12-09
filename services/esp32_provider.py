"""
Real ESP32 Hardware Telemetry Provider.
Replaces MockTelemetryProvider as the active data source for TelemetryService
without modifying dashboard, graphs, alerts, reports, database, or risk prediction.
"""
from datetime import datetime
from database.models import Device, Telemetry
from services.telemetry_service import TelemetryService
from services.validators import parse_bool


class ESP32TelemetryProvider:
    """Adapter for physical ESP32 hardware telemetry payloads."""

    source_name = "ESP32_HARDWARE"

    @staticmethod
    def ingest(payload: dict) -> dict:
        """Normalize and ingest a live JSON packet from an ESP32 microcontroller."""
        return TelemetryService.ingest_telemetry(
            temperature=payload.get("temperature"),
            humidity=payload.get("humidity", 50.0),
            pressure=payload.get("pressure"),
            battery_voltage=payload.get("battery_voltage"),
            battery_enabled=parse_bool(
                payload.get("battery_enabled"),
                default=payload.get("battery_voltage") is not None,
            ),
            door_status=payload.get("door_status", "Closed"),
            rtc_timestamp=payload.get("rtc_timestamp"),
            data_source="ESP32_HARDWARE",
            device_uid=payload.get("device_uid"),
        )

    def generate_reading(
        self,
        previous: Telemetry | None,
        door_override: bool | None = None,
        temp_scenario: str = "normal",
    ) -> dict:
        """
        Return the most recent hardware reading (or safe baseline if none exists yet)
        when a caller requests a synchronous reading without pushing from ESP32.
        """
        if previous is not None and door_override is None and temp_scenario == "normal":
            return {
                "temperature": previous.temperature,
                "humidity": previous.humidity,
                "pressure": previous.pressure,
                "battery_voltage": previous.battery_voltage,
                "battery_enabled": bool(previous.battery_enabled),
                "door_status": previous.door_status,
                "rtc_timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }

        # Support manual test scenarios if explicitly triggered via /api/telemetry/simulate-step
        from services.mock_telemetry import MockTelemetryProvider

        return MockTelemetryProvider().generate_reading(
            previous,
            door_override=door_override,
            temp_scenario=temp_scenario,
        )

    def backfill_history(self, device: Device, days: int = 30) -> int:
        """Real hardware provider does not fabricate synthetic historical readings."""
        return 0

