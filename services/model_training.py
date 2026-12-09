"""Train, evaluate, and persist scikit-learn cold-chain prediction models."""
from datetime import datetime
from pathlib import Path

import joblib
from sklearn.ensemble import IsolationForest, RandomForestRegressor
from sklearn.linear_model import LinearRegression

from database.models import Telemetry
from services.data_preprocessing import build_training_examples
from services.model_evaluation import evaluate_regressor


MODEL_PATH = Path(__file__).resolve().parents[1] / "models" / "ml" / "cold_chain_models.joblib"


def _fit_with_metrics(model, features, targets):
    metrics = evaluate_regressor(model, features, targets)
    model.fit(features, targets)
    return metrics


def train_models(persist=True):
    """Fit on database telemetry; cold-start gaps are augmented with synthetic sequences."""
    history = Telemetry.query.order_by(Telemetry.recorded_at.desc()).limit(10000).all()[::-1]
    fx, fy, rx, ry, ax, used_synthetic = build_training_examples(history)
    forecast = LinearRegression()
    risk = RandomForestRegressor(n_estimators=120, max_depth=10, min_samples_leaf=2,
                                 random_state=47, n_jobs=-1)
    forecast_metrics = _fit_with_metrics(forecast, fx, fy)
    risk_metrics = _fit_with_metrics(risk, rx, ry)
    anomaly = IsolationForest(n_estimators=120, contamination=0.035, random_state=47)
    anomaly.fit(ax)
    bundle = {
        "bundle_version": 1,
        "forecast": forecast,
        "risk": risk,
        "anomaly": anomaly,
        "trained_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "metrics": {"temperature": forecast_metrics, "risk": risk_metrics},
        "training_rows": int(len(history)),
        "synthetic_fallback": used_synthetic,
    }
    if persist:
        try:
            MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
            joblib.dump(bundle, MODEL_PATH)
            bundle["artifact_persisted"] = True
        except OSError:
            # Read-only deployments can still serve predictions from the in-memory models.
            bundle["artifact_persisted"] = False
    return bundle
