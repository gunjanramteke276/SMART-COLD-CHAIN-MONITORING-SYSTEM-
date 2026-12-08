"""Periodic mock telemetry provider and persistence adapter.

The provider only creates sensor values. Persistence and alert rules stay in
TelemetryService.ingest_telemetry, which is also used by the ESP32 endpoint.
"""
import os
import random
import threading
from datetime import datetime
from typing import Protocol

from database.models import Telemetry
from services.telemetry_service import TelemetryService


class TelemetryProvider(Protocol):
    """Contract for a source of normalized cold-chain sensor readings."""

    def generate_reading(self, previous: Telemetry | None) -> dict:
        """Return temperature, humidity, pressure, battery, and door fields."""


class MockTelemetryProvider:
    """Generate slowly varying readings in realistic operating ranges."""

    def generate_reading(self, previous: Telemetry | None) -> dict:
        prev_temp = previous.temperature if previous else 4.5
        prev_humidity = previous.humidity if previous else 58.0
        prev_pressure = previous.pressure if previous and previous.pressure is not None else 1013.2
        prev_battery = (
            previous.battery_voltage
            if previous and previous.battery_voltage is not None
            else 3.82
        )

        # Small correlated steps look like a real cold room and avoid noisy jumps.
        temperature = round(max(3.8, min(5.2, prev_temp + random.uniform(-0.12, 0.12))), 2)
        humidity = round(max(52.0, min(65.0, prev_humidity + random.uniform(-0.7, 0.7))), 1)
        pressure = round(max(1005.0, min(1025.0, prev_pressure + random.uniform(-0.4, 0.4))), 1)
        battery_voltage = round(max(3.55, min(4.10, prev_battery + random.uniform(-0.015, 0.012))), 2)

        was_open = previous is not None and previous.door_status == "Open"
        door_status = "Closed"
        if was_open:
            door_status = "Closed" if random.random() < 0.8 else "Open"
        elif random.random() < 0.015:
            door_status = "Open"

        return {
            "temperature": temperature,
            "humidity": humidity,
            "pressure": pressure,
            "battery_voltage": battery_voltage,
            "battery_enabled": True,
            "door_status": door_status,
            "rtc_timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }


class MockTelemetryService:
    """Generate one mock reading and store it through the shared ingest path."""

    def __init__(self, provider: TelemetryProvider | None = None):
        self.provider = provider or MockTelemetryProvider()

    def record_reading(self) -> dict | None:
        device = TelemetryService.get_default_device()
        # Never let mock readings compete with a connected physical device.
        if TelemetryService.is_esp32_connected(device):
            return None

        previous = (
            Telemetry.query.filter_by(device_id=device.id, data_source="MOCK")
            .order_by(Telemetry.id.desc())
            .first()
        )
        packet = self.provider.generate_reading(previous)
        result = TelemetryService.ingest_telemetry(
            **packet,
            data_source="MOCK",
            device_uid=device.device_uid,
        )
        return result["packet"]


def start_mock_telemetry(app) -> threading.Thread | None:
    """Start a single-process background poller for the given Flask app."""
    if not app.config.get("MOCK_TELEMETRY_ENABLED", False):
        return None

    # Flask's debug reloader imports the app in both parent and child processes.
    if app.debug and os.environ.get("WERKZEUG_RUN_MAIN") != "true":
        return None

    existing = app.extensions.get("mock_telemetry_thread")
    if existing and existing.is_alive():
        return existing

    interval = max(1, int(app.config.get("MOCK_TELEMETRY_INTERVAL_SECONDS", 5)))
    stop_event = threading.Event()
    provider_factory = app.config.get("MOCK_TELEMETRY_PROVIDER_FACTORY")
    provider = provider_factory() if provider_factory else None
    service = MockTelemetryService(provider=provider)

    def run():
        while not stop_event.is_set():
            try:
                with app.app_context():
                    service.record_reading()
            except Exception:
                app.logger.exception("Mock telemetry poll failed")
            stop_event.wait(interval)

    thread = threading.Thread(target=run, name="mock-telemetry", daemon=True)
    app.extensions["mock_telemetry_stop_event"] = stop_event
    app.extensions["mock_telemetry_thread"] = thread
    thread.start()
    return thread
