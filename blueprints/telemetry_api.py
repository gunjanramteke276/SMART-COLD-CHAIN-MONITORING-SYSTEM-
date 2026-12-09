"""
Telemetry & Hardware Control API Blueprint.
Preserves /api/telemetry/live, /api/telemetry/simulate-step, /api/hardware/toggle-bmp280,
and /api/esp32/telemetry, plus Telemetry CRUD endpoints.
"""
from flask import Blueprint, current_app, jsonify, request, session
from blueprints.auth import login_required
from services.telemetry_service import TelemetryService
from services.crud_service import TelemetryCrudService
from services.validators import parse_bool, parse_int, require_json_body
from simulation.iot_simulator import hardware_manager

telemetry_bp = Blueprint("telemetry_api", __name__)


@telemetry_bp.route("/api/telemetry/live", methods=["GET"])
@login_required
def api_live_telemetry():
    device_id = request.args.get("device_id")
    parsed_device_id = parse_int(device_id, "device_id", 1) if device_id else None
    return jsonify(TelemetryService.get_live_dashboard_payload(parsed_device_id))


@telemetry_bp.route("/api/telemetry/history", methods=["GET"])
@login_required
def api_telemetry_history():
    range_key = request.args.get("range", "24h").strip().lower()
    device_id = request.args.get("device_id")
    parsed_device_id = parse_int(device_id, "device_id", 1) if device_id else None
    return jsonify(
        TelemetryService.get_historical_telemetry(
            range_key=range_key,
            device_id=parsed_device_id,
        )
    )


@telemetry_bp.route("/api/telemetry/simulate-step", methods=["POST"])
@login_required
def api_simulate_step():
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return jsonify({"success": False, "error": "Invalid JSON payload."}), 400
    door_override = data.get("door_open")
    if door_override is not None:
        door_override = parse_bool(door_override)
    temp_scenario = str(data.get("temp_scenario", "normal")).strip().lower()
    if temp_scenario not in ("normal", "high", "low"):
        return jsonify({"success": False, "error": "temp_scenario must be 'normal', 'high', or 'low'."}), 400

    packet = hardware_manager.generate_simulated_packet(
        door_override=door_override,
        temp_scenario=temp_scenario,
    )
    return jsonify({"success": True, "packet": packet})


@telemetry_bp.route("/api/hardware/toggle-bmp280", methods=["POST"])
@login_required
def api_toggle_bmp280():
    data = require_json_body(request.get_json(silent=True))
    enabled = parse_bool(data.get("enabled"), default=True)
    device_id = data.get("device_id")
    parsed_device_id = parse_int(device_id, "device_id", 1) if device_id is not None else None
    device = TelemetryService.toggle_bmp280(
        enabled=enabled, device_id=parsed_device_id, user_id=session.get("user_id")
    )
    return jsonify({"success": True, "bmp280_enabled": bool(device.bmp280_enabled)})


@telemetry_bp.route("/api/esp32/telemetry", methods=["POST"])
def api_esp32_telemetry():
    """
    ESP32 payload ingestion endpoint (compatible with existing JSON contract).
    Optional X-API-Key header verified when ESP32_API_KEY is configured in environment.
    """
    expected_key = current_app.config.get("ESP32_API_KEY", "")
    if expected_key:
        provided = request.headers.get("X-API-Key", "").strip()
        if provided != expected_key:
            return jsonify({"success": False, "error": "Invalid or missing device API key."}), 401

    data = request.get_json(silent=True)
    if not isinstance(data, dict) or "temperature" not in data:
        return jsonify({"success": False, "error": "Invalid ESP32 payload schema. 'temperature' is required."}), 400

    res = TelemetryService.ingest_telemetry(
        temperature=data.get("temperature"),
        humidity=data.get("humidity", 50.0),
        pressure=data.get("pressure"),
        battery_voltage=data.get("battery_voltage"),
        battery_enabled=parse_bool(
            data.get("battery_enabled"), default=data.get("battery_voltage") is not None
        ),
        door_status=data.get("door_status", "Closed"),
        rtc_timestamp=data.get("rtc_timestamp"),
        data_source="ESP32_HARDWARE",
        device_uid=data.get("device_uid"),
    )
    return jsonify({
        "success": True,
        "message": "Telemetry received from ESP32.",
        "buzzer_command": res["buzzer_command"],
        "lcd_line1": res["lcd"]["line1"],
        "lcd_line2": res["lcd"]["line2"],
    }), 200


@telemetry_bp.route("/api/telemetry", methods=["GET"])
@login_required
def api_list_telemetry():
    device_id = request.args.get("device_id")
    limit = request.args.get("limit", "100")
    parsed_device_id = parse_int(device_id, "device_id", 1) if device_id else None
    parsed_limit = parse_int(limit, "limit", 1, 1000)
    rows = TelemetryCrudService.list_all(device_id=parsed_device_id, limit=parsed_limit)
    return jsonify({"success": True, "items": [r.to_dict() for r in rows]})


@telemetry_bp.route("/api/telemetry/<int:telemetry_id>", methods=["GET"])
@login_required
def api_get_telemetry(telemetry_id: int):
    row = TelemetryCrudService.get(telemetry_id)
    return jsonify({"success": True, "item": row.to_dict()})


@telemetry_bp.route("/api/telemetry/<int:telemetry_id>", methods=["DELETE"])
@login_required
def api_delete_telemetry(telemetry_id: int):
    TelemetryCrudService.delete(telemetry_id, actor_id=session.get("user_id"))
    return jsonify({"success": True, "deleted_id": telemetry_id})
