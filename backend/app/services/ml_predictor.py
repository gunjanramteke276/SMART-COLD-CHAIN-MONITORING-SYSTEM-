"""AI/ML temperature forecasting pipeline using scikit-learn."""

import math
from typing import Sequence

import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, root_mean_squared_error
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import api_error
from app.db.base import ensure_utc, utcnow
from app.models.container import Container, ContainerStatus
from app.models.prediction import MLPrediction
from app.models.sensor import SensorDevice, SensorReading
from app.services.access import assigned_phc_ids

MIN_TRAINING_ROWS = 12


def _build_feature_vector(window: Sequence[SensorReading]) -> list[float]:
    """Build feature vector from a chronological window of 4 readings (t-3, t-2, t-1, t)."""
    r0, r1, r2, r3 = window[-4], window[-3], window[-2], window[-1]
    temps = [r0.temperature_c, r1.temperature_c, r2.temperature_c, r3.temperature_c]
    delta_1 = r3.temperature_c - r2.temperature_c
    delta_3 = r3.temperature_c - r0.temperature_c
    rolling_mean = float(np.mean(temps))
    rolling_std = float(np.std(temps))
    ts = ensure_utc(r3.recorded_at)
    hour_angle = (ts.hour + ts.minute / 60.0) / 24.0 * 2.0 * math.pi
    return [
        r3.temperature_c,
        r2.temperature_c,
        r1.temperature_c,
        delta_1,
        delta_3,
        rolling_mean,
        rolling_std,
        r3.humidity_pct,
        1.0 if r3.door_open else 0.0,
        1.0 if r3.power_on else 0.0,
        math.sin(hour_angle),
        math.cos(hour_angle),
    ]


def forecast_container(
    readings: Sequence[SensorReading],
    *,
    horizon_minutes: int = 60,
) -> dict:
    """Train and evaluate a forecasting model on historical readings for one container."""
    if len(readings) < 4:
        raise ValueError("At least 4 readings are required to generate a forecast.")

    current_temp = readings[-1].temperature_c
    is_simulated = any(r.is_simulated for r in readings)

    if len(readings) < MIN_TRAINING_ROWS:
        # Insufficient samples for tree ensemble: use damped linear rate-of-change fallback.
        recent_deltas = [readings[i].temperature_c - readings[i - 1].temperature_c for i in range(1, len(readings))]
        avg_delta = float(np.mean(recent_deltas))
        pred_temp = round(current_temp + 0.5 * avg_delta, 2)
        std = float(np.std([r.temperature_c for r in readings]))
        return {
            "current_temp_c": round(current_temp, 2),
            "predicted_temp_c": pred_temp,
            "predicted_fluctuation_c": round(pred_temp - current_temp, 2),
            "horizon_minutes": horizon_minutes,
            "confidence_low_c": round(pred_temp - max(0.5, std), 2),
            "confidence_high_c": round(pred_temp + max(0.5, std), 2),
            "model_name": "DampedTrendFallback (insufficient samples)",
            "sample_count": len(readings),
            "mae": None,
            "rmse": None,
            "is_simulated_data": is_simulated,
        }

    X_rows: list[list[float]] = []
    y_rows: list[float] = []
    for idx in range(3, len(readings) - 1):
        X_rows.append(_build_feature_vector(readings[idx - 3 : idx + 1]))
        y_rows.append(readings[idx + 1].temperature_c)

    X = np.array(X_rows, dtype=float)
    y = np.array(y_rows, dtype=float)

    # Time-ordered holdout split (last 20%, minimum 2 points) for honest MAE & RMSE.
    split_idx = max(4, int(len(X) * 0.8))
    if split_idx >= len(X) - 1:
        split_idx = len(X) - 2

    X_train, y_train = X[:split_idx], y[:split_idx]
    X_test, y_test = X[split_idx:], y[split_idx:]

    eval_model = RandomForestRegressor(n_estimators=60, max_depth=6, random_state=42)
    eval_model.fit(X_train, y_train)
    test_preds = eval_model.predict(X_test)
    mae = round(float(mean_absolute_error(y_test, test_preds)), 3)
    rmse = round(float(root_mean_squared_error(y_test, test_preds)), 3)

    # Refit on all available supervised pairs for the next-step forecast.
    full_model = RandomForestRegressor(n_estimators=60, max_depth=6, random_state=42)
    full_model.fit(X, y)

    latest_features = np.array([_build_feature_vector(readings[-4:])], dtype=float)
    tree_preds = np.array([tree.predict(latest_features)[0] for tree in full_model.estimators_], dtype=float)
    pred_temp = round(float(np.mean(tree_preds)), 2)
    pred_std = float(np.std(tree_preds))
    margin = max(0.3, 1.64 * pred_std, rmse)

    return {
        "current_temp_c": round(current_temp, 2),
        "predicted_temp_c": pred_temp,
        "predicted_fluctuation_c": round(pred_temp - current_temp, 2),
        "horizon_minutes": horizon_minutes,
        "confidence_low_c": round(pred_temp - margin, 2),
        "confidence_high_c": round(pred_temp + margin, 2),
        "model_name": "Trend model v1",
        "sample_count": len(readings),
        "mae": mae,
        "rmse": rmse,
        "is_simulated_data": is_simulated,
    }


def run_predictions_for_user(
    db: Session,
    user_id: str,
    *,
    phc_id: str | None = None,
    container_id: str | None = None,
    horizon_minutes: int = 60,
) -> list[MLPrediction]:
    allowed = assigned_phc_ids(db, user_id)
    if not allowed:
        return []
    if phc_id is not None:
        if phc_id not in allowed:
            raise api_error(403, "PHC_FORBIDDEN", "You are not assigned to this PHC.")
        target = [phc_id]
    else:
        target = allowed

    stmt = select(Container).where(
        Container.phc_id.in_(target),
        Container.status != ContainerStatus.DECOMMISSIONED,
    )
    if container_id is not None:
        stmt = stmt.where(Container.id == container_id)
    containers = list(db.scalars(stmt.order_by(Container.container_code)).all())

    if container_id is not None and not containers:
        cont = db.get(Container, container_id)
        if cont is None:
            raise api_error(404, "CONTAINER_NOT_FOUND", "Container not found.")
        raise api_error(403, "PHC_FORBIDDEN", "You are not assigned to this PHC.")

    created: list[MLPrediction] = []
    now = utcnow()

    for cont in containers:
        device = db.scalar(select(SensorDevice).where(SensorDevice.container_id == cont.id))
        if device is None:
            continue
        # Train on the current device only, so old simulated rows never mix
        # with live hardware telemetry.
        readings = list(
            db.scalars(
                select(SensorReading)
                .where(SensorReading.container_id == cont.id, SensorReading.device_id == device.id)
                .order_by(SensorReading.recorded_at.asc())
                .limit(500)
            ).all()
        )
        # Use only the current data source. A device can hold older simulated
        # rows from before it was switched to real hardware, and mixing the two
        # would make the forecast and the accuracy numbers wrong.
        if readings:
            latest_is_simulated = readings[-1].is_simulated
            while readings and readings[0].is_simulated != latest_is_simulated:
                readings.pop(0)
        if len(readings) < 4:
            continue

        result = forecast_container(readings, horizon_minutes=horizon_minutes)
        pred = MLPrediction(
            phc_id=cont.phc_id,
            container_id=cont.id,
            current_temp_c=result["current_temp_c"],
            predicted_temp_c=result["predicted_temp_c"],
            predicted_fluctuation_c=result["predicted_fluctuation_c"],
            horizon_minutes=result["horizon_minutes"],
            confidence_low_c=result["confidence_low_c"],
            confidence_high_c=result["confidence_high_c"],
            model_name=result["model_name"],
            sample_count=result["sample_count"],
            mae=result["mae"],
            rmse=result["rmse"],
            is_simulated_data=result["is_simulated_data"],
            predicted_at=now,
        )
        db.add(pred)
        created.append(pred)

    db.commit()
    for p in created:
        db.refresh(p)
    return created


def list_predictions_for_user(
    db: Session,
    user_id: str,
    *,
    phc_id: str | None = None,
    container_id: str | None = None,
    limit: int = 50,
) -> list[MLPrediction]:
    allowed = assigned_phc_ids(db, user_id)
    if not allowed:
        return []
    if phc_id is not None:
        if phc_id not in allowed:
            raise api_error(403, "PHC_FORBIDDEN", "You are not assigned to this PHC.")
        target = [phc_id]
    else:
        target = allowed

    stmt = select(MLPrediction).where(MLPrediction.phc_id.in_(target))
    if container_id is not None:
        cont = db.get(Container, container_id)
        if cont is None:
            raise api_error(404, "CONTAINER_NOT_FOUND", "Container not found.")
        if cont.phc_id not in target:
            raise api_error(403, "PHC_FORBIDDEN", "You are not assigned to this PHC.")
        stmt = stmt.where(MLPrediction.container_id == container_id)

    return list(db.scalars(stmt.order_by(MLPrediction.predicted_at.desc()).limit(limit)).all())
