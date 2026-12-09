"""
Simulated sensor source for demos and tests.

The simulator only creates values. Storage, alerts and excursions stay in
TelemetryService.ingest, the same path the ESP32 uses.
"""
import math
import os
import random
import threading
from datetime import datetime, timedelta

from database.models import Device, Telemetry
from extensions import db


class SimulatedSource:
    """Produce slowly varying readings that look like a real cold room."""

    source_name = "SIMULATED"

    def generate(self, previous: Telemetry | None, door_override=None, scenario="normal") -> dict:
        last_temp = previous.temperature if previous else 4.5
        last_humidity = previous.humidity if previous else 58.0
        last_pressure = previous.pressure if previous and previous.pressure is not None else 1013.2

        if scenario == "high":
            temperature = min(25.0, max(9.3, last_temp + random.uniform(0.6, 1.4)))
        elif scenario == "low":
            temperature = max(-5.0, min(1.2, last_temp - random.uniform(0.6, 1.4)))
        else:
            temperature = min(5.4, max(3.6, last_temp + random.uniform(-0.15, 0.15)))

        humidity = min(68.0, max(50.0, last_humidity + random.uniform(-0.8, 0.8)))
        pressure = min(1025.0, max(1005.0, last_pressure + random.uniform(-0.4, 0.4)))

        if door_override is not None:
            door_status = "Open" if door_override else "Closed"
        elif previous is not None and previous.door_status == "Open":
            door_status = "Closed" if random.random() < 0.8 else "Open"
        else:
            door_status = "Open" if random.random() < 0.02 else "Closed"

        return {
            "temperature": round(temperature, 2),
            "humidity": round(humidity, 1),
            "pressure": round(pressure, 1),
            "door_status": door_status,
            "rtc_timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }


def backfill_history(days: int = 30, device_id: int | None = None) -> int:
    """Fill older telemetry so the 7-day and 30-day charts are not empty."""
    device = db.session.get(Device, device_id) if device_id else Device.query.first()
    if not device:
        return 0

    newest = (
        Telemetry.query.filter_by(device_id=device.id)
        .order_by(Telemetry.recorded_at.desc())
        .first()
    )
    if newest and newest.recorded_at >= datetime.now() - timedelta(hours=24):
        return 0

    anchor = datetime.now()
    start = anchor - timedelta(days=days)
    rows = []
    rng = random.Random(7)
    cursor = start

    while cursor < anchor - timedelta(hours=24):
        hours = (cursor - start).total_seconds() / 3600.0
        drift = math.sin((hours / 24.0) * 2 * math.pi)
        temperature = round(4.6 + 0.5 * drift + rng.uniform(-0.3, 0.3), 2)
        rows.append(
            Telemetry(
                device_id=device.id,
                refrigerator_id=device.refrigerator_id,
                recorded_at=cursor,
                rtc_timestamp=cursor.strftime("%Y-%m-%d %H:%M:%S"),
                temperature=temperature,
                humidity=round(58.0 - 2.0 * drift + rng.uniform(-1.5, 1.5), 1),
                pressure=round(1013.5 + rng.uniform(-1.0, 1.0), 1),
                pressure_enabled=bool(device.bmp280_enabled),
                door_status="Closed",
                buzzer_active=False,
                temp_status="Safe",
                battery_enabled=False,
                data_source="SIMULATED",
            )
        )
        cursor += timedelta(hours=6)

    if rows:
        db.session.add_all(rows)
        db.session.commit()
    return len(rows)


def start_poller(app):
    """Write one simulated reading every N seconds when MOCK_TELEMETRY_ENABLED is on."""
    if not app.config.get("MOCK_TELEMETRY_ENABLED", False):
        return None
    if app.debug and os.environ.get("WERKZEUG_RUN_MAIN") != "true":
        return None

    running = app.extensions.get("simulator_thread")
    if running and running.is_alive():
        return running

    interval = max(1, int(app.config.get("MOCK_TELEMETRY_INTERVAL_SECONDS", 5)))
    stop_event = threading.Event()

    def run():
        source = SimulatedSource()
        while not stop_event.is_set():
            try:
                with app.app_context():
                    from services.telemetry import TelemetryService

                    device = TelemetryService.get_default_device()
                    previous = TelemetryService.get_latest(device.id)
                    reading = source.generate(
                        previous,
                        door_override=None,
                        scenario="normal",
                    )
                    TelemetryService.ingest(**reading, data_source="SIMULATED")
            except Exception:  # pragma: no cover - keep the poller alive
                app.logger.exception("Simulated telemetry write failed")
            stop_event.wait(interval)

    thread = threading.Thread(target=run, name="telemetry-simulator", daemon=True)
    app.extensions["simulator_thread"] = thread
    thread.start()
    return thread
