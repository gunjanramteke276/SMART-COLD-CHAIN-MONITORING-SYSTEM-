"""Periodic mock telemetry provider and persistence adapter.

The provider only creates sensor values. Persistence and alert rules stay in
TelemetryService.ingest_telemetry, which is also used by the ESP32 endpoint.
"""
import math
import os
import random
import threading
from datetime import datetime, timedelta
from typing import Protocol

from extensions import db
from database.models import Device, Telemetry
from services.telemetry_service import TelemetryService


class TelemetryProvider(Protocol):
    """Contract for a source of normalized cold-chain sensor readings."""

    def generate_reading(self, previous: Telemetry | None) -> dict:
        """Return temperature, humidity, pressure, battery, and door fields."""


class MockTelemetryProvider:
    """Generate slowly varying readings in realistic operating ranges."""

    source_name = "MOCK"

    def generate_reading(
        self,
        previous: Telemetry | None,
        door_override: bool | None = None,
        temp_scenario: str = "normal",
    ) -> dict:
        prev_temp = previous.temperature if previous else 4.5
        prev_humidity = previous.humidity if previous else 58.0
        prev_pressure = previous.pressure if previous and previous.pressure is not None else 1013.2
        prev_battery = (
            previous.battery_voltage
            if previous and previous.battery_voltage is not None
            else 3.82
        )

        if temp_scenario == "high":
            temperature = round(min(25.0, prev_temp + random.uniform(0.5, 1.2)), 2)
        elif temp_scenario == "low":
            temperature = round(max(-5.0, prev_temp - random.uniform(0.5, 1.2)), 2)
        else:
            # Small correlated steps look like a real cold room and avoid noisy jumps.
            temperature = round(max(3.8, min(5.2, prev_temp + random.uniform(-0.12, 0.12))), 2)

        humidity = round(max(52.0, min(65.0, prev_humidity + random.uniform(-0.7, 0.7))), 1)
        pressure = round(max(1005.0, min(1025.0, prev_pressure + random.uniform(-0.4, 0.4))), 1)
        battery_voltage = round(max(3.55, min(4.10, prev_battery + random.uniform(-0.015, 0.012))), 2)

        if door_override is not None:
            door_status = "Open" if door_override else "Closed"
        else:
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

    def backfill_history(self, device, days: int = 30) -> int:
        return MockTelemetryService.backfill_historical_data(days=days, device_id=device.id)


class MockTelemetryService:
    """Generate one mock reading and store it through the shared ingest path."""

    def __init__(self, provider: TelemetryProvider | None = None):
        self.provider = provider or MockTelemetryProvider()

    def record_reading(self) -> dict | None:
        # The configured poller owns its provider; API hardware ingestion remains independent.
        TelemetryService.set_provider(self.provider)
        return TelemetryService.record_from_provider()

    @staticmethod
    def backfill_historical_data(days: int = 30, device_id: int | None = None) -> int:
        """Populate realistic 30-day mock telemetry if historical data is missing."""
        device = db.session.get(Device, device_id) if device_id else TelemetryService.get_default_device()
        if not device:
            return 0

        now = datetime.now()
        oldest = (
            Telemetry.query.filter_by(device_id=device.id)
            .order_by(Telemetry.recorded_at.asc())
            .first()
        )
        # Skip if we already have telemetry spanning more than 24 hours
        if oldest and (now - oldest.recorded_at) >= timedelta(hours=24):
            return 0

        end_anchor = oldest.recorded_at - timedelta(minutes=30) if oldest else now
        start_anchor = now - timedelta(days=days)
        if end_anchor <= start_anchor:
            return 0

        rows = []
        # 6-hour intervals for days 2..30, and 1-hour intervals for the most recent 24h
        recent_cutoff = now - timedelta(hours=24)
        cursor = start_anchor
        rng = random.Random(42)

        while cursor <= end_anchor:
            hours_elapsed = (cursor - start_anchor).total_seconds() / 3600.0
            diurnal = math.sin((hours_elapsed / 24.0) * 2.0 * math.pi)
            temp = round(4.6 + 0.55 * diurnal + rng.uniform(-0.35, 0.35), 2)
            humidity = round(58.0 - 2.5 * diurnal + rng.uniform(-1.8, 1.8), 1)
            pressure = round(1013.5 + 3.2 * math.sin(hours_elapsed / 48.0) + rng.uniform(-0.8, 0.8), 1)
            temp_status = TelemetryService.classify_temperature(temp)

            rows.append(
                Telemetry(
                    device_id=device.id,
                    refrigerator_id=device.refrigerator_id,
                    recorded_at=cursor,
                    rtc_timestamp=cursor.strftime("%Y-%m-%d %H:%M:%S"),
                    temperature=temp,
                    humidity=humidity,
                    pressure=pressure,
                    pressure_enabled=bool(device.bmp280_enabled),
                    door_status="Closed",
                    buzzer_active=False,
                    temp_status=temp_status,
                    battery_voltage=None,
                    battery_enabled=False,
                    data_source="MOCK",
                    created_at=cursor,
                )
            )
            step = timedelta(hours=1) if cursor >= recent_cutoff else timedelta(hours=6)
            cursor += step

        if rows:
            db.session.add_all(rows)
            db.session.commit()
        return len(rows)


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
