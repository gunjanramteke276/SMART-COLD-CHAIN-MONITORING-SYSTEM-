"""Forecast telemetry, assess environmental/vaccine risk, and persist insights."""
import json
from threading import RLock

import joblib

from database.models import (Device, RiskAssessment, Telemetry, VaccineBatch,
                             VaccineStorageRule, current_ts)
from extensions import db
from services.data_preprocessing import ENV_FEATURES, feature_vector, resample_rows
from services.model_training import MODEL_PATH, train_models


class PredictionService:
    """Application service for the scikit-learn cold-chain prediction engine."""

    _models = None
    _model_lock = RLock()
    HORIZONS = (30, 60, 120)

    @classmethod
    def _get_models(cls, force_retrain=False):
        with cls._model_lock:
            if force_retrain:
                cls._models = train_models(persist=True)
            elif cls._models is None:
                if MODEL_PATH.exists():
                    try:
                        stored = joblib.load(MODEL_PATH)
                        if stored.get("bundle_version") != 1:
                            raise ValueError("Model artifact version is outdated")
                        cls._models = stored
                    except Exception:
                        cls._models = train_models(persist=True)
                else:
                    cls._models = train_models(persist=True)
        return cls._models

    @classmethod
    def retrain(cls):
        with cls._model_lock:
            cls._models = train_models(persist=True)
        return {
            "trained_at": cls._models["trained_at"],
            "training_rows": cls._models["training_rows"],
            "synthetic_fallback": cls._models["synthetic_fallback"],
            "artifact_persisted": cls._models.get("artifact_persisted", MODEL_PATH.exists()),
            "metrics": cls._models["metrics"],
        }

    @staticmethod
    def _recent_rows(device_id, limit=5000):
        return (Telemetry.query.filter_by(device_id=device_id)
                .order_by(Telemetry.recorded_at.desc(), Telemetry.id.desc())
                .limit(limit).all()[::-1])

    @classmethod
    def forecast(cls, device: Device):
        raw_rows = cls._recent_rows(device.id)
        rows = resample_rows(raw_rows)
        models = cls._get_models()
        predictions = {}
        for minutes in cls.HORIZONS:
            forecast_features, _ = feature_vector(rows[-12:], minutes)
            value = float(models["forecast"].predict([forecast_features])[0])
            value = round(max(-30.0, min(60.0, value)), 2)
            predictions[f"{minutes}m"] = value
        current = raw_rows[-1].temperature if raw_rows else (rows[-1]["temperature"] if rows else 4.5)
        mae = models["metrics"]["temperature"].get("mae") or 0.5
        confidence = max(35.0, min(98.0, 94.0 - mae * 8.0 - (4.0 if models["synthetic_fallback"] else 0.0)))
        return {
            "success": True,
            "device_uid": device.device_uid,
            "current_temperature": round(float(current), 2),
            "predictions": predictions,
            "labels": ["Now", "30 min", "1 hour", "2 hours"],
            "values": [round(float(current), 2), predictions["30m"], predictions["60m"], predictions["120m"]],
            "confidence": round(confidence, 1),
            "confidence_label": "High" if confidence >= 80 else "Moderate" if confidence >= 60 else "Limited",
            "model": "LinearRegression",
            "trained_at": models["trained_at"],
            "training_rows": models["training_rows"],
            "synthetic_fallback": models["synthetic_fallback"],
            "mae_c": mae,
        }

    @staticmethod
    def _trend_insights(rows, min_temp, max_temp):
        recent = rows[-12:]
        if len(recent) < 2:
            return [], ["Collect more readings to establish environmental trends."], {}
        first, last = recent[0], recent[-1]
        duration_min = max(1.0, (last["recorded_at"] - first["recorded_at"]).total_seconds() / 60)
        per_hour = (last["temperature"] - first["temperature"]) * 60 / duration_min
        changes = {
            "temperature_change_c": round(last["temperature"] - first["temperature"], 2),
            "temperature_trend_c_per_hour": round(per_hour, 2),
            "humidity_change_pct": round(last["humidity"] - first["humidity"], 1),
            "pressure_change_hpa": round(last["pressure"] - first["pressure"], 1),
            "door_open_rate": round(sum(r["door_status"] == "Open" for r in recent) / len(recent), 2),
            "battery_change_v": round(last["battery_voltage"] - first["battery_voltage"], 2),
        }
        insights, actions = [], []
        if per_hour > 0.6:
            insights.append({"code": "WARMING_TREND", "severity": "Warning", "message": f"Temperature is rising at {per_hour:.1f}°C per hour."})
            actions.append("Check the power supply, cooling cycle, and door seal.")
        if per_hour < -0.6:
            insights.append({"code": "COOLING_TREND", "severity": "Warning", "message": f"Temperature is falling at {abs(per_hour):.1f}°C per hour."})
            actions.append("Check thermostat settings to avoid freeze damage.")
        if not min_temp <= last["temperature"] <= max_temp:
            insights.append({"code": "TEMPERATURE_LIMIT", "severity": "Critical", "message": "Current temperature is outside the selected vaccine storage range."})
        humidity_delta = abs(changes["humidity_change_pct"])
        if humidity_delta >= 12:
            insights.append({"code": "HUMIDITY_SHIFT", "severity": "Warning", "message": f"Humidity changed by {changes['humidity_change_pct']:+.1f} percentage points."})
            actions.append("Inspect the door seal and humidity sensor placement.")
        if abs(changes["pressure_change_hpa"]) >= 8:
            insights.append({"code": "PRESSURE_SHIFT", "severity": "Info", "message": "A sudden pressure change was detected; check sensor calibration."})
        if changes["door_open_rate"] >= 0.35:
            insights.append({"code": "DOOR_ACTIVITY", "severity": "Warning", "message": "The door has been open repeatedly in recent readings."})
            actions.append("Reduce door-open time and verify the latch.")
        if changes["battery_change_v"] <= -0.12 or last["battery_voltage"] < 3.65:
            insights.append({"code": "BATTERY_DECLINE", "severity": "Warning", "message": f"Battery level is low or falling ({last['battery_voltage']:.2f}V)."})
            actions.append("Check backup power and recharge or replace the battery.")
        return insights, list(dict.fromkeys(actions)), changes

    @staticmethod
    def _risk_level(score):
        return "Critical" if score >= 80 else "High" if score >= 60 else "Medium" if score >= 30 else "Low"

    @classmethod
    def evaluate_environment(cls, device: Device, refrigerator=None, latest=None, persist=True,
                             min_temp_override=None, max_temp_override=None):
        refrigerator = refrigerator or device.refrigerator
        latest = latest or Telemetry.query.filter_by(device_id=device.id).order_by(Telemetry.id.desc()).first()
        min_temp = float(min_temp_override if min_temp_override is not None else
                         refrigerator.target_min_temp if refrigerator else 2.0)
        max_temp = float(max_temp_override if max_temp_override is not None else
                         refrigerator.target_max_temp if refrigerator else 8.0)
        raw_rows = cls._recent_rows(device.id)
        rows = resample_rows(raw_rows)
        forecast = cls.forecast(device)
        models = cls._get_models()
        env_features, _ = feature_vector(rows[-12:])
        _, risk_features = feature_vector(rows[-12:], min_temp=min_temp, max_temp=max_temp)
        risk_features = risk_features[:6] + [forecast["predictions"]["30m"], forecast["predictions"]["60m"], forecast["predictions"]["120m"], min_temp, max_temp]
        model_score = float(models["risk"].predict([risk_features])[0])
        anomaly = models["anomaly"]
        anomaly_score = float(anomaly.decision_function([env_features])[0])
        is_anomaly = int(anomaly.predict([env_features])[0]) < 0
        anomaly_component = min(100.0, max(0.0, 50.0 - anomaly_score * 110.0)) if is_anomaly else 0.0
        score = round(max(0.0, min(100.0, model_score * 0.78 + anomaly_component * 0.22)), 1)
        current_temp = latest.temperature if latest else (rows[-1]["temperature"] if rows else 4.5)
        current_deviation = max(current_temp - max_temp if current_temp > max_temp else
                                min_temp - current_temp if current_temp < min_temp else 0, 0)
        # Preserve a deterministic safety floor when the model sees a critical excursion.
        score = max(score, min(100.0, round(current_deviation * 24.0, 1)))

        importance = models["risk"].feature_importances_
        feature_names = ENV_FEATURES + ["predicted_30m", "predicted_60m", "predicted_120m", "storage_min", "storage_max"]
        contributions = sorted(
            [{"feature": name, "importance": round(float(weight), 3)}
             for name, weight in zip(feature_names, importance)],
            key=lambda item: item["importance"], reverse=True,
        )[:5]
        insights, actions, changes = cls._trend_insights(rows, min_temp, max_temp)
        current_door = latest.door_status if latest else (rows[-1]["door_status"] if rows else "Closed")
        current_battery = latest.battery_voltage if latest and latest.battery_voltage is not None else (rows[-1]["battery_voltage"] if rows else None)
        low_battery = bool(current_battery is not None and current_battery < 3.65)
        temperature_out_of_range = bool(raw_rows and not min_temp <= current_temp <= max_temp)
        open_rows = []
        for row in reversed(raw_rows[-30:]):
            if row.door_status != "Open":
                break
            open_rows.append(row)
        door_open_seconds = ((open_rows[0]["recorded_at"] - open_rows[-1]["recorded_at"]).total_seconds()
                             if len(open_rows) > 1 else 0)
        door_open_too_long = door_open_seconds >= 60 or len(open_rows) >= 3
        if temperature_out_of_range:
            code = "HIGH_TEMP" if current_temp > max_temp else "LOW_TEMP"
            if not any(item["code"] == code for item in insights):
                insights.append({"code": code, "severity": "Critical", "message": f"Temperature {current_temp:.1f}°C is outside the {min_temp:.1f}°C–{max_temp:.1f}°C storage range."})
            actions.append("Check the refrigeration unit and protect stored vaccine batches.")
            score = max(score, 60.0 if current_temp > max_temp + 2.0 or current_temp < min_temp - 1.5 else 30.0)
        if low_battery:
            if not any(item["code"] == "LOW_BATTERY" for item in insights):
                insights.append({"code": "LOW_BATTERY", "severity": "Warning", "message": f"Backup battery is low ({rows[-1]['battery_voltage']:.2f}V)."})
            actions.append("Connect backup power or recharge the battery.")
            score = max(score, 30.0)
        if raw_rows and current_door == "Open":
            code = "DOOR_OPEN_TOO_LONG" if door_open_too_long else "DOOR_OPEN"
            if not any(item["code"] == code for item in insights):
                insights.append({"code": code, "severity": "Warning" if door_open_too_long else "Info",
                                 "message": "The refrigerator door has remained open." if door_open_too_long else "The refrigerator door is currently open."})
            if door_open_too_long:
                score = max(score, 30.0)
                actions.append("Close the refrigerator door and verify its latch.")
        if is_anomaly:
            insights.insert(0, {"code": "ANOMALY", "severity": "Warning", "message": "Isolation Forest detected an unusual combination of sensor values."})
            actions.append("Inspect the readings and sensor connections for an abnormal environmental change.")

        temp_values = [forecast["current_temperature"], *forecast["predictions"].values()]
        if max(temp_values) > max_temp:
            insights.append({"code": "PREDICTED_HIGH_TEMP", "severity": "Warning", "message": f"Forecast reaches {max(temp_values):.1f}°C, above the {max_temp:.1f}°C storage limit."})
            actions.append("Investigate cooling performance before the forecast reaches the storage limit.")
        if min(temp_values) < min_temp:
            insights.append({"code": "PREDICTED_LOW_TEMP", "severity": "Warning", "message": f"Forecast reaches {min(temp_values):.1f}°C, below the {min_temp:.1f}°C storage limit."})
            actions.append("Adjust cooling to prevent freeze damage.")

        for label, value in (("humidity", rows[-1]["humidity"] if rows else None),
                             ("pressure", rows[-1]["pressure"] if rows else None),
                             ("door", rows[-1]["door_status"] if rows else None),
                             ("battery", rows[-1]["battery_voltage"] if rows else None)):
            if label == "humidity" and value is not None and not 25 <= value <= 85:
                score = min(100, score + 8)
            elif label == "door" and value == "Open":
                score = min(100, score + 10)
            elif label == "battery" and value is not None and value < 3.65:
                score = min(100, score + 12)
        score = round(score, 1)
        level = cls._risk_level(score)
        level_label = "High Risk" if level == "High" else "Medium Risk" if level == "Medium" else f"{level} Risk" if level in ("Low", "Critical") else level
        if actions:
            recommendation = " ".join(dict.fromkeys(actions))
        else:
            recommendation = "Continue routine cold-chain monitoring and review predictions at the next check."
        warning_payload = [{"code": insight["code"], "severity": insight["severity"], "message": insight["message"]} for insight in insights]
        summary = (insights[0]["message"] if insights else
                   f"ML models estimate stable conditions within {min_temp:.1f}°C–{max_temp:.1f}°C storage limits.")
        result = {
            "risk_level": level_label,
            "risk_class": level,
            "risk_score": score,
            "assessment_method": "SCIKIT_LEARN_ML",
            "summary": summary,
            "recommendation": recommendation,
            "warnings": warning_payload,
            "factors": {
                "temperature_out_of_range": temperature_out_of_range,
                "door_open_too_long": door_open_too_long,
                "low_battery": low_battery,
            },
            "feature_importance": {item["feature"]: item["importance"] for item in contributions},
            "contributing_factors": contributions,
            "confidence": forecast["confidence"],
            "predicted_temperature": forecast["predictions"],
            "temperature_prediction": forecast,
            "environmental_insights": insights,
            "environmental_changes": changes,
            "anomaly_detected": is_anomaly,
            "evaluated_at": current_ts().strftime("%Y-%m-%d %H:%M:%S"),
        }
        if persist:
            cls._store_assessment(refrigerator.id if refrigerator else device.refrigerator_id,
                                  None, result)
        return result

    @classmethod
    def evaluate_vaccine_risks(cls, refrigerator_id=None, vaccine_id=None, batch_id=None,
                               persist_history=True):
        query = VaccineBatch.query.filter(VaccineBatch.status == "In Storage")
        if refrigerator_id is not None:
            query = query.filter_by(refrigerator_id=refrigerator_id)
        if batch_id is not None:
            query = query.filter_by(id=batch_id)
        if vaccine_id is not None:
            query = query.filter_by(vaccine_id=vaccine_id)
        output = []
        for batch in query.all():
            rule = batch.vaccine.storage_rules.order_by(VaccineStorageRule.id.asc()).first()
            min_temp = float(rule.min_temp_c if rule else 2.0)
            max_temp = float(rule.max_temp_c if rule else 8.0)
            critical_low = float(rule.critical_low_c if rule else min_temp - 2)
            critical_high = float(rule.critical_high_c if rule else max_temp + 2)
            device = batch.refrigerator.devices.order_by(Device.id.asc()).first()
            if not device:
                continue
            risk = cls.evaluate_environment(device, batch.refrigerator, persist=False,
                                            min_temp_override=min_temp, max_temp_override=max_temp)
            temp_values = [risk["temperature_prediction"]["current_temperature"], *risk["predicted_temperature"].values()]
            excursion = max([max_temp - t if t > max_temp else min_temp - t if t < min_temp else 0 for t in temp_values] + [0])
            critical_breach = min(temp_values) < critical_low or max(temp_values) > critical_high
            latest = Telemetry.query.filter_by(device_id=device.id).order_by(Telemetry.id.desc()).first()
            humidity = latest.humidity if latest else None
            humidity_low = rule.min_humidity_pct if rule else None
            humidity_high = rule.max_humidity_pct if rule else None
            humidity_breach = (humidity is not None and
                               ((humidity_low is not None and humidity < humidity_low) or
                                (humidity_high is not None and humidity > humidity_high)))
            excursion_limit = int(rule.max_excursion_minutes if rule else 30)
            recent = (Telemetry.query.filter_by(device_id=device.id)
                      .order_by(Telemetry.recorded_at.desc(), Telemetry.id.desc())
                      .limit(1000).all())
            excursion_rows = []
            for reading in recent:
                if min_temp <= reading.temperature <= max_temp:
                    break
                if (excursion_rows and
                        (excursion_rows[-1].recorded_at - reading.recorded_at).total_seconds() > 15 * 60):
                    break
                excursion_rows.append(reading)
            excursion_minutes = 0.0
            if len(excursion_rows) > 1:
                excursion_minutes = max(0.0, (excursion_rows[0].recorded_at -
                                               excursion_rows[-1].recorded_at).total_seconds() / 60.0)
            sustained_excursion = excursion_minutes >= excursion_limit
            score = round(min(100.0, risk["risk_score"] + max(0, excursion) * 12 +
                              (25 if critical_breach else 0) + (10 if humidity_breach else 0) +
                              (20 if sustained_excursion else 0)), 1)
            if humidity_breach:
                risk["recommendation"] += " Review humidity conditions for this vaccine."
            if critical_breach:
                risk["recommendation"] += " Escalate immediately because the forecast crosses a critical storage limit."
            if sustained_excursion:
                risk["recommendation"] += f" Escalate this batch after {excursion_minutes:.0f} minutes outside its permitted range."
            item = {
                "vaccine_id": batch.vaccine_id,
                "vaccine_name": batch.vaccine.name,
                "batch_id": batch.id,
                "batch_number": batch.batch_number,
                "refrigerator_id": batch.refrigerator_id,
                "storage_range_c": {"min": min_temp, "max": max_temp},
                "critical_range_c": {"min": critical_low, "max": critical_high},
                "humidity_pct": humidity,
                "humidity_range_pct": {"min": humidity_low, "max": humidity_high},
                "temperature_excursion_minutes": round(excursion_minutes, 1),
                "maximum_excursion_minutes": excursion_limit,
                "risk_score": score,
                "risk_level": cls._risk_level(score),
                "confidence": risk["confidence"],
                "summary": f"{batch.vaccine.name} ({batch.batch_number}): " +
                           (f"forecast approaches/exceeds its {min_temp:g}–{max_temp:g}°C storage range."
                            if excursion > 0 else f"forecast remains within its {min_temp:g}–{max_temp:g}°C storage range.") +
                           (" Humidity is outside this vaccine's recommended range." if humidity_breach else "") +
                           (f" Temperature has remained outside range for {excursion_minutes:.0f} minutes." if sustained_excursion else ""),
                "recommended_actions": [risk["recommendation"]] if excursion > 0 or humidity_breach or critical_breach or sustained_excursion or risk["risk_score"] >= 30 else [],
            }
            output.append(item)
            if persist_history:
                cls._store_assessment(batch.refrigerator_id, batch.id, {
                    "risk_level": item["risk_level"], "risk_score": score,
                    "assessment_method": "SCIKIT_LEARN_ML",
                    "summary": item["summary"],
                    "recommendation": " ".join(item["recommended_actions"]),
                })
        return {"success": True, "items": output}

    @staticmethod
    def _store_assessment(refrigerator_id, batch_id, result):
        if refrigerator_id is None:
            return
        latest = (RiskAssessment.query.filter_by(refrigerator_id=refrigerator_id,
                                                vaccine_batch_id=batch_id,
                                                assessment_method="SCIKIT_LEARN_ML")
                  .order_by(RiskAssessment.assessed_at.desc()).first())
        now = current_ts()
        if latest and (now - latest.assessed_at).total_seconds() < 60:
            return
        details = {key: value for key, value in result.items()
                   if key not in ("risk_level", "risk_score", "assessment_method", "summary", "recommendation")}
        summary = result.get("summary", "ML prediction")
        if details:
            summary += "\nML_DETAILS:" + json.dumps(details, separators=(",", ":"), default=str)
        db.session.add(RiskAssessment(
            refrigerator_id=refrigerator_id, vaccine_batch_id=batch_id,
            risk_level=result["risk_level"], risk_score=result["risk_score"],
            assessment_method="SCIKIT_LEARN_ML", summary=summary,
            recommendation=result.get("recommendation", ""), assessed_at=now,
        ))
        db.session.commit()

    @classmethod
    def environmental_insights(cls, device):
        result = cls.evaluate_environment(device, persist=False)
        return {
            "success": True,
            "device_uid": device.device_uid,
            "insights": result["environmental_insights"],
            "changes": result["environmental_changes"],
            "anomaly_detected": result["anomaly_detected"],
            "contributing_factors": result["contributing_factors"],
            "recommended_actions": [part.strip() for part in result["recommendation"].split(".") if part.strip()],
            "risk_score": result["risk_score"],
        }
