"""Telemetry feature extraction and synthetic training data preparation."""
from __future__ import annotations

from datetime import datetime, timedelta
import math
import random

import numpy as np


ENV_FEATURES = ["temperature", "temp_slope", "humidity", "pressure", "door_rate", "battery"]
FORECAST_FEATURES = ENV_FEATURES + ["horizon_minutes"]
RISK_FEATURES = ENV_FEATURES + ["temp_30m", "temp_60m", "temp_120m", "min_temp", "max_temp"]


def _value(row, name, default=None):
    if isinstance(row, dict):
        return row.get(name, default)
    return getattr(row, name, default)


def normalize_rows(rows):
    normalized = []
    for row in rows:
        at = _value(row, "recorded_at")
        if at is None:
            stamp = _value(row, "timestamp")
            try:
                at = datetime.strptime(stamp, "%Y-%m-%d %H:%M:%S") if stamp else None
            except ValueError:
                at = None
        normalized.append({
            "recorded_at": at or datetime.now(),
            "temperature": float(_value(row, "temperature", 4.5) or 4.5),
            "humidity": float(_value(row, "humidity", 55.0) or 55.0),
            "pressure": float(_value(row, "pressure", 1013.0) or 1013.0),
            "door_status": str(_value(row, "door_status", "Closed") or "Closed"),
            "battery_voltage": float(_value(row, "battery_voltage", 3.8) or 3.8),
        })
    return sorted(normalized, key=lambda item: item["recorded_at"])


def resample_rows(rows, interval_minutes=5):
    """Aggregate sensor packets into a stable 5-minute cadence for training and inference."""
    normalized = normalize_rows(rows)
    buckets = {}
    for row in normalized:
        at = row["recorded_at"]
        minute = (at.minute // interval_minutes) * interval_minutes
        bucket_at = at.replace(minute=minute, second=0, microsecond=0)
        buckets.setdefault(bucket_at, []).append(row)
    result = []
    for at, values in sorted(buckets.items()):
        result.append({
            "recorded_at": at,
            "temperature": sum(r["temperature"] for r in values) / len(values),
            "humidity": sum(r["humidity"] for r in values) / len(values),
            "pressure": sum(r["pressure"] for r in values) / len(values),
            "door_status": "Open" if any(r["door_status"] == "Open" for r in values) else "Closed",
            "battery_voltage": sum(r["battery_voltage"] for r in values) / len(values),
        })
    return result


def generate_synthetic_telemetry(count=2500, interval_minutes=5, seed=47):
    """Create plausible correlated sensor sequences for cold-start model fitting."""
    rng = random.Random(seed)
    now = datetime.now()
    rows = []
    temp, humidity, pressure, battery = 4.6, 56.0, 1013.0, 3.92
    door_remaining = 0
    excursion_remaining = 0
    for i in range(count):
        at = now - timedelta(minutes=interval_minutes * (count - i))
        phase = math.sin(i / 288 * 2 * math.pi)
        temp += rng.uniform(-0.10, 0.10) + (0.03 if door_remaining else 0)
        temp = max(2.2, min(7.6, temp + (4.8 + 0.2 * phase - temp) * 0.05))
        if excursion_remaining <= 0 and rng.random() < 0.004:
            excursion_remaining = rng.randint(2, 8)
        if excursion_remaining > 0:
            temp = max(-1.5, min(13.0, temp + rng.choice((-1, 1)) * rng.uniform(0.2, 0.6)))
            excursion_remaining -= 1
        humidity = max(35, min(75, humidity + rng.uniform(-1.0, 1.0)))
        pressure = max(985, min(1030, pressure + rng.uniform(-0.5, 0.5)))
        battery = max(3.55, min(4.15, battery - rng.uniform(0.00001, 0.0003)))
        if door_remaining <= 0 and rng.random() < 0.018:
            door_remaining = rng.randint(1, 6)
        door = "Open" if door_remaining > 0 else "Closed"
        door_remaining = max(0, door_remaining - 1)
        rows.append({"recorded_at": at, "temperature": round(temp, 2),
                     "humidity": round(humidity, 1), "pressure": round(pressure, 1),
                     "door_status": door, "battery_voltage": round(battery, 2)})
    return rows


def feature_vector(window, horizon_minutes=0, min_temp=2.0, max_temp=8.0):
    window = window[-12:] or [{"temperature": 4.5, "humidity": 55, "pressure": 1013,
                               "door_status": "Closed", "battery_voltage": 3.8}]
    temps = np.array([r["temperature"] for r in window], dtype=float)
    elapsed_steps = max(1.0, (window[-1]["recorded_at"] - window[0]["recorded_at"]).total_seconds() / 300.0) if len(window) > 1 else 1.0
    slope = float((temps[-1] - temps[0]) / elapsed_steps)
    env = [float(temps[-1]), slope, float(window[-1]["humidity"]),
           float(window[-1]["pressure"]),
           float(sum(r["door_status"] == "Open" for r in window) / len(window)),
           float(window[-1]["battery_voltage"])]
    return env + [float(horizon_minutes)], env + [float(min_temp), float(max_temp)]


def build_training_examples(rows, minimum=30):
    """Return temporal forecast examples and environmental risk-score examples."""
    normalized = resample_rows(rows)
    source = normalized
    used_synthetic = len(source) < minimum
    if used_synthetic:
        source = generate_synthetic_telemetry(max(2500, minimum * 20))

    horizon_minutes = (30, 60, 120)
    source = source[-5000:]
    recorded = np.array([r["recorded_at"].timestamp() for r in source], dtype=float)
    forecast_x, forecast_y, risk_x, risk_y, anomaly_x = [], [], [], [], []
    for i in range(12, len(source) - 24):
        window = source[max(0, i - 11):i + 1]
        current = source[i]
        for minutes in horizon_minutes:
            target_time = recorded[i] + minutes * 60
            target_index = int(np.searchsorted(recorded, target_time, side="left"))
            # Reject sparse readings that cannot supervise the requested time horizon.
            if target_index < len(source) and recorded[target_index] - target_time <= 15 * 60:
                fx, _ = feature_vector(window, minutes)
                forecast_x.append(fx)
                forecast_y.append(source[target_index]["temperature"])

        fx0, rx = feature_vector(window)
        min_temp, max_temp = 2.0, 8.0
        future_values = []
        for minutes in (30, 60, 120):
            target_time = recorded[i] + minutes * 60
            target_index = int(np.searchsorted(recorded, target_time, side="left"))
            future_values.append(source[target_index]["temperature"] if target_index < len(source) else current["temperature"])
        rx = rx[:6] + future_values + [min_temp, max_temp]
        future = rx[6:9]
        deviation = max([value - max_temp if value > max_temp else min_temp - value if value < min_temp else 0 for value in future] + [0])
        score = min(100.0, deviation * 24 + abs(rx[1]) * 18 + rx[4] * 26 + max(0, 3.7 - rx[5]) * 35)
        if current["humidity"] < 25 or current["humidity"] > 85:
            score += 12
        risk_x.append(rx)
        risk_y.append(min(100.0, score))
        anomaly_x.append(fx0)

    # Synthetic samples fill gaps in sparse legacy readings while preserving real examples.
    if len(forecast_x) < minimum:
        used_synthetic = True
        synthetic = generate_synthetic_telemetry(max(2500, minimum * 20), seed=73)
        sx, sy, sr, sv, _ = build_training_examples(synthetic, minimum=0)
        forecast_x.extend(sx)
        forecast_y.extend(sy)
        risk_x.extend(sr)
        risk_y.extend(sv)
        anomaly_x.extend([feature_vector(synthetic[max(0, i-11):i+1])[0] for i in range(12, len(synthetic), 5)])

    return (np.asarray(forecast_x, dtype=float), np.asarray(forecast_y, dtype=float),
            np.asarray(risk_x, dtype=float), np.asarray(risk_y, dtype=float),
            np.asarray(anomaly_x, dtype=float), used_synthetic)
