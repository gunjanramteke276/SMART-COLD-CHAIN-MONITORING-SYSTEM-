"""Holdout metrics for the forecasting and environmental risk estimators."""
from sklearn.metrics import mean_absolute_error, r2_score


def evaluate_regressor(model, features, targets):
    if len(features) < 8:
        return {"mae": None, "r2": None, "samples": int(len(features))}
    split = max(2, int(len(features) * 0.8))
    x_train, x_test = features[:split], features[split:]
    y_train, y_test = targets[:split], targets[split:]
    model.fit(x_train, y_train)
    predictions = model.predict(x_test)
    return {
        "mae": round(float(mean_absolute_error(y_test, predictions)), 3),
        "r2": round(float(r2_score(y_test, predictions)), 3),
        "samples": int(len(features)),
    }
