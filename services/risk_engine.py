"""
Rule-based Cold Chain Risk Engine.
Evaluates live and recent database telemetry to classify cold chain risk as:
- Low Risk
- Medium Risk
- High Risk
"""
from datetime import datetime, timedelta
from database.models import Alert, Device, Refrigerator, Telemetry, TemperatureExcursion
from services.telemetry_service import TelemetryService


class ColdChainRiskEngine:
    """Deterministic rule-based risk evaluation for vaccine cold chain units."""

    LOW_BATTERY_THRESHOLD_V = 3.65
    WARN_BATTERY_THRESHOLD_V = 3.75
    DOOR_OPEN_TOO_LONG_SECONDS = 60

    @classmethod
    def evaluate(
        cls,
        device: Device,
        refrigerator: Refrigerator | None = None,
        latest: Telemetry | None = None,
    ) -> dict:
        if refrigerator is None:
            refrigerator = device.refrigerator

        if latest is None:
            latest = TelemetryService.get_latest_reading(device_id=device.id)

        min_c = refrigerator.target_min_temp if refrigerator else 2.0
        max_c = refrigerator.target_max_temp if refrigerator else 8.0

        score = 0.0
        warnings: list[dict] = []
        recommendations: list[str] = []

        temp_out_of_range = False
        door_open_too_long = False
        low_battery = False

        if latest:
            # Rule 1: Temperature outside safe range increases risk
            temp = latest.temperature
            if temp > max_c:
                temp_out_of_range = True
                deviation = temp - max_c
                score += 60.0 if deviation >= 2.0 else 40.0
                warnings.append({
                    "code": "HIGH_TEMP",
                    "severity": "Critical" if deviation >= 2.0 else "Warning",
                    "message": f"Temperature {temp:.1f}°C exceeds safe upper limit ({max_c:.1f}°C).",
                })
                recommendations.append("Inspect refrigeration unit cooling and door seal immediately.")
            elif temp < min_c:
                temp_out_of_range = True
                deviation = min_c - temp
                score += 60.0 if deviation >= 1.5 else 40.0
                warnings.append({
                    "code": "LOW_TEMP",
                    "severity": "Critical" if deviation >= 1.5 else "Warning",
                    "message": f"Temperature {temp:.1f}°C is below safe lower limit ({min_c:.1f}°C).",
                })
                recommendations.append("Adjust thermostat to prevent freeze damage to vaccines.")

            # Rule 2: Door open too long creates a warning
            if latest.door_status == "Open":
                open_duration_sec = cls._estimate_door_open_seconds(device.id, latest)
                if open_duration_sec >= cls.DOOR_OPEN_TOO_LONG_SECONDS:
                    door_open_too_long = True
                    score += 30.0
                    mins = max(1, int(round(open_duration_sec / 60.0)))
                    warnings.append({
                        "code": "DOOR_OPEN_TOO_LONG",
                        "severity": "Warning",
                        "message": f"Door open too long (~{mins} min). Close lid to prevent thermal excursion.",
                    })
                    recommendations.append("Close refrigerator door and verify latch.")
                else:
                    score += 10.0
                    warnings.append({
                        "code": "DOOR_OPEN",
                        "severity": "Info",
                        "message": "Storage door is currently open.",
                    })

            # Rule 3: Low battery creates a warning
            if latest.battery_voltage is not None:
                if latest.battery_voltage < cls.LOW_BATTERY_THRESHOLD_V:
                    low_battery = True
                    score += 25.0
                    warnings.append({
                        "code": "LOW_BATTERY",
                        "severity": "Warning",
                        "message": f"Low battery warning ({latest.battery_voltage:.2f}V < {cls.LOW_BATTERY_THRESHOLD_V:.2f}V).",
                    })
                    recommendations.append("Connect backup power or replace/recharge battery.")
                elif latest.battery_voltage < cls.WARN_BATTERY_THRESHOLD_V:
                    score += 10.0
                    warnings.append({
                        "code": "BATTERY_DECLINING",
                        "severity": "Info",
                        "message": f"Battery voltage declining ({latest.battery_voltage:.2f}V).",
                    })

        # Factor in active open excursions or unacknowledged door alerts
        if refrigerator:
            open_excursions = TemperatureExcursion.query.filter_by(
                refrigerator_id=refrigerator.id, status="Open"
            ).count()
            if open_excursions > 0 and not temp_out_of_range:
                score += 20.0
                warnings.append({
                    "code": "OPEN_EXCURSION",
                    "severity": "Warning",
                    "message": f"{open_excursions} open temperature excursion(s) pending resolution.",
                })

        unack_door_alerts = Alert.query.filter_by(
            device_id=device.id, alert_type="DOOR_OPEN", acknowledged=False
        ).count()
        if unack_door_alerts >= 2 and not door_open_too_long:
            door_open_too_long = True
            score += 25.0
            warnings.append({
                "code": "DOOR_OPEN_TOO_LONG",
                "severity": "Warning",
                "message": f"Repeated/prolonged door open alerts ({unack_door_alerts} unacknowledged).",
            })
            recommendations.append("Check door sensor and operator handling practices.")

        score = round(min(100.0, max(0.0, score)), 1)

        if score >= 60.0:
            risk_level = "High Risk"
        elif score >= 25.0:
            risk_level = "Medium Risk"
        else:
            risk_level = "Low Risk"

        summary = (
            warnings[0]["message"]
            if warnings
            else f"All parameters within safe cold chain limits ({min_c:.1f}°C–{max_c:.1f}°C)."
        )
        recommendation = (
            " ".join(dict.fromkeys(recommendations))
            if recommendations
            else "Continue routine cold chain monitoring."
        )

        return {
            "risk_level": risk_level,
            "risk_score": score,
            "assessment_method": "RULE_BASED",
            "summary": summary,
            "recommendation": recommendation,
            "warnings": warnings,
            "factors": {
                "temperature_out_of_range": temp_out_of_range,
                "door_open_too_long": door_open_too_long,
                "low_battery": low_battery,
            },
            "evaluated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

    @staticmethod
    def _estimate_door_open_seconds(device_id: int, latest: Telemetry) -> float:
        """Estimate continuous door-open duration from recent telemetry rows."""
        recent = TelemetryService.get_recent_readings(device_id=device_id, limit=30)
        earliest_open = latest.recorded_at
        consecutive_open = 0
        for row in recent:
            if row.door_status == "Open":
                earliest_open = row.recorded_at
                consecutive_open += 1
            else:
                break

        elapsed = (latest.recorded_at - earliest_open).total_seconds()
        # If multiple consecutive simulated steps are Open within a few seconds, treat >=3 steps as prolonged
        if elapsed < ColdChainRiskEngine.DOOR_OPEN_TOO_LONG_SECONDS and consecutive_open >= 3:
            return float(ColdChainRiskEngine.DOOR_OPEN_TOO_LONG_SECONDS)
        return max(0.0, elapsed)
