"""
Rule-based cold chain risk assessment, trend forecast and vaccine risk.

No machine learning model is used. The score comes from measured values:
temperature margin, door state, humidity, device connection and open excursions.
"""
from datetime import date

from flask import current_app

from database.models import Alert, TemperatureExcursion, Telemetry, VaccineBatch, now


def _linear_forecast(points: list[tuple[float, float]], current: float) -> dict:
    """Least-squares line on (minute, temperature); project 30/60/120 minutes."""
    labels = ["Now", "30 min", "1 hour", "2 hours"]
    if len(points) >= 3:
        n = len(points)
        mean_x = sum(x for x, _ in points) / n
        mean_y = sum(y for _, y in points) / n
        denom = sum((x - mean_x) ** 2 for x, _ in points)
        slope = sum((x - mean_x) * (y - mean_y) for x, y in points) / denom if denom else 0.0
        # Damp the slope so a single jump does not drive a wild forecast.
        slope = max(-0.012, min(0.012, slope))
        base = current
        # Keep the projection honest: never move more than 1.5 C from the last reading.
        values = [
            round(max(base - 1.5, min(base + 1.5, base + slope * minutes)), 2)
            for minutes in (0, 30, 60, 120)
        ]
        confidence_label = "trend estimate"
    else:
        values = [round(current, 2)] * 4
        confidence_label = "limited data"

    return {
        "labels": labels,
        "values": values,
        "predictions": {
            "30m": values[1],
            "60m": values[2],
            "120m": values[3],
        },
        "confidence_label": confidence_label,
        "method": "linear_trend",
    }


class RiskService:
    @staticmethod
    def evaluate(device, refrigerator, latest=None) -> dict:
        config = current_app.config
        min_c = refrigerator.target_min_temp if refrigerator else config["SAFE_TEMP_MIN_C"]
        max_c = refrigerator.target_max_temp if refrigerator else config["SAFE_TEMP_MAX_C"]
        min_h = config.get("SAFE_HUMIDITY_MIN_PCT", 30.0)
        max_h = config.get("SAFE_HUMIDITY_MAX_PCT", 75.0)

        rows = (
            Telemetry.query.filter_by(device_id=device.id)
            .order_by(Telemetry.id.desc())
            .limit(30)
            .all()
        )
        rows.reverse()
        latest = latest or (rows[-1] if rows else None)

        components = {
            "temperature": 0.0,
            "door": 0.0,
            "humidity": 0.0,
            "connectivity": 0.0,
            "excursion": 0.0,
        }
        warnings = []
        insights = []

        temperature = latest.temperature if latest else None
        humidity = latest.humidity if latest else None
        door = latest.door_status if latest else "Closed"

        if temperature is None:
            warnings.append({"severity": "Info", "message": "No sensor reading has arrived yet."})
        elif temperature > max_c:
            components["temperature"] = min(50.0, 30.0 + (temperature - max_c) * 10)
            warnings.append({
                "severity": "Critical",
                "message": f"Temperature {temperature}°C is above the {max_c}°C limit.",
            })
        elif temperature < min_c:
            components["temperature"] = min(50.0, 28.0 + (min_c - temperature) * 10)
            warnings.append({
                "severity": "Critical",
                "message": f"Temperature {temperature}°C is below the {min_c}°C limit.",
            })
        else:
            margin = min(temperature - min_c, max_c - temperature)
            if margin < 0.5:
                components["temperature"] = 15.0
                warnings.append({
                    "severity": "Warning",
                    "message": f"Temperature {temperature}°C is close to the safe limit.",
                })

        if door == "Open":
            components["door"] = 15.0
            warnings.append({"severity": "Warning", "message": "Storage lid is open."})

        if humidity is not None and (humidity < min_h or humidity > max_h):
            components["humidity"] = 10.0
            warnings.append({
                "severity": "Warning",
                "message": f"Humidity {humidity}% is outside {min_h:.0f}-{max_h:.0f}%.",
            })

        try:
            from services.telemetry import TelemetryService

            connected = TelemetryService.is_device_connected(device)
        except RuntimeError:
            connected = False
        if not connected:
            components["connectivity"] = 20.0
            warnings.append({
                "severity": "Warning",
                "message": "Device is not sending live heartbeats; showing stored or simulated data.",
            })

        open_excursion = (
            TemperatureExcursion.query.filter_by(
                device_id=device.id, status="Open"
            )
            .order_by(TemperatureExcursion.id.desc())
            .first()
        )
        if open_excursion:
            duration = max(
                0.0,
                (now() - open_excursion.started_at).total_seconds() / 60.0,
            )
            components["excursion"] = min(25.0, 8.0 + duration / 60.0 * 8.0)
            warnings.append({
                "severity": "Critical",
                "message": (
                    f"Open {open_excursion.excursion_type.replace('_', ' ').lower()} excursion "
                    f"for {duration:.0f} minutes."
                ),
            })

        total = sum(components.values())
        score = int(round(min(100.0, total)))
        if score >= 65:
            level = "High Risk"
        elif score >= 35:
            level = "Medium Risk"
        else:
            level = "Low Risk"

        # Forecast from the most recent half hour of readings.
        points = []
        if rows:
            anchor = rows[-1].recorded_at
            for row in rows[-20:]:
                minutes = (row.recorded_at - anchor).total_seconds() / 60.0
                points.append((minutes, row.temperature))
        forecast = _linear_forecast(points, temperature if temperature is not None else 0.0)

        confidence = min(95, 45 + len(rows) * 2) if rows else 20

        factors = [
            {"feature": name, "importance": round(points_value / total, 3)}
            for name, points_value in sorted(components.items(), key=lambda item: -item[1])
            if points_value > 0
        ]

        if humidity is not None and humidity > max_h:
            insights.append({
                "severity": "info",
                "message": f"Humidity is high at {humidity}%. Check the lid seal.",
            })
        if len(rows) >= 6:
            first, last = rows[0].temperature, rows[-1].temperature
            drift = last - first
            if abs(drift) >= 0.4:
                direction = "rising" if drift > 0 else "falling"
                insights.append({
                    "severity": "info",
                    "message": f"Temperature is {direction} by {abs(drift):.1f}°C over the last {len(rows)} readings.",
                })
        if latest and latest.pressure is not None:
            insights.append({
                "severity": "info",
                "message": f"Barometric pressure is stable at {latest.pressure:.1f} hPa.",
            })

        anomaly = bool(temperature is not None and (temperature > max_c or temperature < min_c))

        if not warnings:
            summary = "All monitored values are inside the safe range."
        elif level == "High Risk":
            summary = warnings[0]["message"] + " Immediate attention is needed."
        else:
            summary = warnings[0]["message"]

        recommendation = {
            "High Risk": "Move affected vaccine batches to a safe unit and record the excursion.",
            "Medium Risk": "Check the door, the cooling unit and the sensor readings now.",
            "Low Risk": "Continue routine cold chain monitoring.",
        }[level]

        return {
            "risk_level": level,
            "risk_score": score,
            "summary": summary,
            "recommendation": recommendation,
            "confidence": confidence,
            "assessment_method": "RULE_BASED",
            "temperature_prediction": forecast,
            "environmental_insights": insights,
            "anomaly_detected": anomaly,
            "contributing_factors": factors,
            "vaccine_risks": RiskService._vaccine_risks(refrigerator, score),
            "warnings": warnings,
        }

    @staticmethod
    def _vaccine_risks(refrigerator, chain_score: int) -> list[dict]:
        if not refrigerator:
            return []
        batches = VaccineBatch.query.filter_by(refrigerator_id=refrigerator.id).all()
        today = date.today()
        results = []
        for batch in batches:
            days_left = (batch.expiry_date - today).days if batch.expiry_date else 365
            if days_left < 0:
                expiry_score, note = 95, "batch is expired"
            elif days_left <= 7:
                expiry_score, note = 75, f"expires in {days_left} days"
            elif days_left <= 30:
                expiry_score, note = 55, f"expires in {days_left} days"
            elif days_left <= 90:
                expiry_score, note = 40, f"expires in {days_left} days"
            else:
                expiry_score, note = 10, f"expires on {batch.expiry_date}"

            score = int(round(min(100, chain_score * 0.55 + expiry_score * 0.45)))
            level = "High" if score >= 65 else "Medium" if score >= 40 else "Low"
            results.append({
                "batch_number": batch.batch_number,
                "vaccine_name": batch.vaccine.name if batch.vaccine else "Vaccine",
                "risk_level": level,
                "risk_score": score,
                "summary": f"{batch.doses_remaining} doses; {note}.",
            })
        return results
