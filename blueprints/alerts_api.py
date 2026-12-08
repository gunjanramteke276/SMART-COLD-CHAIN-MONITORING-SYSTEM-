"""
Alerts Management API Blueprint.
Preserves /api/alerts/acknowledge/<id> and /api/alerts/clear-all,
and adds full alert querying, creation, resolution, and deletion.
"""
from flask import Blueprint, jsonify, request, session
from blueprints.auth import login_required
from services.alert_service import AlertService
from services.validators import parse_bool, parse_float, parse_int, require_fields, require_json_body

alerts_bp = Blueprint("alerts_api", __name__)


@alerts_bp.route("/api/alerts", methods=["GET"])
@login_required
def api_list_alerts():
    alert_type = request.args.get("alert_type")
    severity = request.args.get("severity")
    acknowledged = request.args.get("acknowledged")
    resolved = request.args.get("resolved")
    limit = parse_int(request.args.get("limit", "100"), "limit", 1, 500)

    ack_bool = parse_bool(acknowledged) if acknowledged is not None else None
    res_bool = parse_bool(resolved) if resolved is not None else None

    items = AlertService.list_alerts(
        alert_type=alert_type,
        severity=severity,
        acknowledged=ack_bool,
        resolved=res_bool,
        limit=limit,
    )
    return jsonify({"success": True, "items": [a.to_dict() for a in items], "alerts": [a.to_dict() for a in items]})


@alerts_bp.route("/api/alerts/<int:alert_id>", methods=["GET"])
@login_required
def api_get_alert(alert_id: int):
    alert = AlertService.get_alert(alert_id)
    return jsonify({"success": True, "item": alert.to_dict()})


@alerts_bp.route("/api/alerts", methods=["POST"])
@login_required
def api_create_alert():
    data = require_json_body(request.get_json(silent=True))
    require_fields(data, ["device_id", "refrigerator_id", "alert_type", "severity", "message"])
    temp_val = (
        parse_float(data["temperature_at_trigger"], "temperature_at_trigger")
        if data.get("temperature_at_trigger") is not None
        else None
    )
    alert = AlertService.create_alert(
        device_id=parse_int(data["device_id"], "device_id", 1),
        refrigerator_id=parse_int(data["refrigerator_id"], "refrigerator_id", 1),
        alert_type=str(data["alert_type"]).strip().upper(),
        severity=str(data["severity"]).strip().capitalize(),
        message=str(data["message"]).strip(),
        temperature_at_trigger=temp_val,
        buzzer_triggered=parse_bool(data.get("buzzer_triggered"), True),
        rtc_timestamp=data.get("rtc_timestamp"),
        excursion_id=parse_int(data["excursion_id"], "excursion_id", 1) if data.get("excursion_id") is not None else None,
    )
    return jsonify({"success": True, "item": alert.to_dict()}), 201


@alerts_bp.route("/api/alerts/acknowledge/<int:alert_id>", methods=["POST"])
@login_required
def api_acknowledge_alert(alert_id: int):
    alert = AlertService.acknowledge_alert(alert_id, user_id=session.get("user_id"))
    return jsonify({"success": True, "alert_id": alert.id, "item": alert.to_dict()})


@alerts_bp.route("/api/alerts/resolve/<int:alert_id>", methods=["POST"])
@login_required
def api_resolve_alert(alert_id: int):
    alert = AlertService.resolve_alert(alert_id, user_id=session.get("user_id"))
    return jsonify({"success": True, "alert_id": alert.id, "item": alert.to_dict()})


@alerts_bp.route("/api/alerts/clear-all", methods=["POST"])
@login_required
def api_clear_alerts():
    count = AlertService.acknowledge_all(user_id=session.get("user_id"))
    return jsonify({"success": True, "acknowledged_count": count, "message": "All alerts acknowledged."})


@alerts_bp.route("/api/alerts/<int:alert_id>", methods=["DELETE"])
@login_required
def api_delete_alert(alert_id: int):
    AlertService.delete_alert(alert_id, user_id=session.get("user_id"))
    return jsonify({"success": True, "deleted_id": alert_id})
