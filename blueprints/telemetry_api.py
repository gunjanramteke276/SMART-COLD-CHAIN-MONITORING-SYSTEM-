"""Telemetry ingest, live status, history and hardware control endpoints."""
from flask import Blueprint, current_app, jsonify, request, session

from blueprints.auth import login_required
from database.models import Telemetry
from extensions import db
from services.errors import NotFoundError, ValidationError
from services.telemetry import TelemetryService

telemetry_bp = Blueprint("telemetry_api", __name__)


def _device_id_arg():
    raw = request.args.get("device_id")
    if not raw:
        return None
    try:
        return int(raw)
    except ValueError:
        raise ValidationError("device_id must be a whole number.")


@telemetry_bp.route("/api/telemetry/live", methods=["GET"])
@login_required
def live_telemetry():
    return jsonify(TelemetryService.live_payload(_device_id_arg()))


@telemetry_bp.route("/api/telemetry/history", methods=["GET"])
@login_required
def telemetry_history():
    range_key = (request.args.get("range") or "24h").strip().lower()
    return jsonify(TelemetryService.history(range_key, _device_id_arg()))


@telemetry_bp.route("/api/telemetry/simulate-step", methods=["POST"])
@login_required
def simulate_step():
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        raise ValidationError("Invalid JSON payload.")

    door_open = data.get("door_open")
    if door_open is not None:
        door_open = bool(door_open)
    scenario = str(data.get("temp_scenario", "normal")).strip().lower()

    packet = TelemetryService.simulate(door_open=door_open, scenario=scenario)
    return jsonify({"success": True, "packet": packet})


@telemetry_bp.route("/api/hardware/toggle-bmp280", methods=["POST"])
@login_required
def toggle_bmp280():
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        raise ValidationError("Invalid JSON payload.")

    device = TelemetryService.toggle_bmp280(
        enabled=bool(data.get("enabled", True)),
        device_id=data.get("device_id"),
        user_id=session.get("user_id"),
    )
    return jsonify({"success": True, "bmp280_enabled": bool(device.bmp280_enabled)})


@telemetry_bp.route("/api/esp32/telemetry", methods=["POST"])
def esp32_telemetry():
    """ESP32 push endpoint. Optional X-API-Key when ESP32_API_KEY is set."""
    expected_key = current_app.config.get("ESP32_API_KEY", "")
    if expected_key and request.headers.get("X-API-Key", "").strip() != expected_key:
        return jsonify({"success": False, "error": "Invalid or missing device API key."}), 401

    data = request.get_json(silent=True)
    if not isinstance(data, dict) or "temperature" not in data:
        return jsonify({
            "success": False,
            "error": "Payload must be JSON with a 'temperature' field.",
        }), 400

    result = TelemetryService.ingest(
        temperature=data["temperature"],
        humidity=data.get("humidity", 50.0),
        pressure=data.get("pressure"),
        door_status=data.get("door_status", "Closed"),
        rtc_timestamp=data.get("rtc_timestamp"),
        device_uid=data.get("device_uid"),
        data_source="ESP32_HARDWARE",
    )
    return jsonify({
        "success": True,
        "message": "Telemetry received from ESP32.",
        "buzzer_command": result["buzzer_command"],
        "lcd_line1": result["lcd"]["line1"],
        "lcd_line2": result["lcd"]["line2"],
    })


@telemetry_bp.route("/api/telemetry", methods=["GET"])
@login_required
def list_telemetry():
    try:
        limit = min(1000, max(1, int(request.args.get("limit", 100))))
    except ValueError:
        raise ValidationError("limit must be a whole number.")
    rows = TelemetryService.list_readings(_device_id_arg(), limit)
    return jsonify({"success": True, "items": [row.to_dict() for row in rows]})


@telemetry_bp.route("/api/telemetry/<int:telemetry_id>", methods=["GET"])
@login_required
def get_telemetry(telemetry_id: int):
    row = db.session.get(Telemetry, telemetry_id)
    if not row:
        raise NotFoundError(f"Reading #{telemetry_id} not found.")
    return jsonify({"success": True, "item": row.to_dict()})


@telemetry_bp.route("/api/telemetry/<int:telemetry_id>", methods=["DELETE"])
@login_required
def delete_telemetry(telemetry_id: int):
    TelemetryService.delete_reading(telemetry_id)
    return jsonify({"success": True, "deleted_id": telemetry_id})
