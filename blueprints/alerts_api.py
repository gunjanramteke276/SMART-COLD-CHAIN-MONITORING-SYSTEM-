"""Alert list, acknowledge, resolve and delete endpoints."""
from flask import Blueprint, jsonify, request, session

from blueprints.auth import login_required
from services.alerts import AlertService
from services.errors import ValidationError

alerts_bp = Blueprint("alerts_api", __name__)


def _bool_arg(name):
    raw = request.args.get(name)
    if raw is None or raw == "":
        return None
    return raw.strip().lower() in ("1", "true", "yes")


def _limit():
    try:
        return min(500, max(1, int(request.args.get("limit", 100))))
    except ValueError:
        raise ValidationError("limit must be a whole number.")


@alerts_bp.route("/api/alerts", methods=["GET"])
@login_required
def list_alerts():
    items = AlertService.list(
        alert_type=request.args.get("alert_type"),
        severity=request.args.get("severity"),
        acknowledged=_bool_arg("acknowledged"),
        resolved=_bool_arg("resolved"),
        limit=_limit(),
    )
    payload = [alert.to_dict() for alert in items]
    return jsonify({"success": True, "items": payload, "alerts": payload})


@alerts_bp.route("/api/alerts/<int:alert_id>", methods=["GET"])
@login_required
def get_alert(alert_id: int):
    return jsonify({"success": True, "item": AlertService.get(alert_id).to_dict()})


@alerts_bp.route("/api/alerts", methods=["POST"])
@login_required
def create_alert():
    data = request.get_json(silent=True) or {}
    required = ("device_id", "refrigerator_id", "alert_type", "message")
    missing = [field for field in required if not data.get(field)]
    if missing:
        raise ValidationError(f"Missing fields: {', '.join(missing)}.")

    alert = AlertService.create(
        device_id=int(data["device_id"]),
        refrigerator_id=int(data["refrigerator_id"]),
        alert_type=str(data["alert_type"]).strip().upper(),
        severity=str(data.get("severity", "Warning")).strip().capitalize(),
        message=str(data["message"]).strip(),
        temperature_at_trigger=data.get("temperature_at_trigger"),
        buzzer_triggered=bool(data.get("buzzer_triggered", True)),
        rtc_timestamp=data.get("rtc_timestamp"),
    )
    if alert is None:
        return jsonify({"success": True, "message": "Duplicate alert suppressed by cooldown."}), 200
    return jsonify({"success": True, "item": alert.to_dict()}), 201


@alerts_bp.route("/api/alerts/acknowledge/<int:alert_id>", methods=["POST"])
@login_required
def acknowledge_alert(alert_id: int):
    alert = AlertService.acknowledge(alert_id, session.get("user_id"))
    return jsonify({"success": True, "alert_id": alert.id, "item": alert.to_dict()})


@alerts_bp.route("/api/alerts/resolve/<int:alert_id>", methods=["POST"])
@login_required
def resolve_alert(alert_id: int):
    alert = AlertService.resolve(alert_id, session.get("user_id"))
    return jsonify({"success": True, "alert_id": alert.id, "item": alert.to_dict()})


@alerts_bp.route("/api/alerts/clear-all", methods=["POST"])
@login_required
def clear_alerts():
    count = AlertService.acknowledge_all(session.get("user_id"))
    return jsonify({
        "success": True,
        "acknowledged_count": count,
        "message": "All alerts acknowledged.",
    })


@alerts_bp.route("/api/alerts/<int:alert_id>", methods=["DELETE"])
@login_required
def delete_alert(alert_id: int):
    AlertService.delete(alert_id)
    return jsonify({"success": True, "deleted_id": alert_id})
