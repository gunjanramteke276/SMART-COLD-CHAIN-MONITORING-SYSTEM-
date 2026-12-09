"""
Modular REST CRUD API Blueprint for all Domain Entities:
- Facilities, Users, Refrigerators, Devices, Sensors
- Vaccines, Vaccine Storage Rules, Vaccine Batches
- Temperature Excursions, Risk Assessments, Corrective Actions, Audit Logs
"""
from flask import Blueprint, jsonify, request, session
from blueprints.auth import login_required
from services.audit_service import AuditService
from services.crud_service import (
    CorrectiveActionService,
    DeviceService,
    ExcursionService,
    FacilityService,
    RefrigeratorService,
    RiskAssessmentService,
    SensorService,
    StorageRuleService,
    UserService,
    VaccineBatchService,
    VaccineService,
)
from services.validators import parse_int, require_json_body

resources_bp = Blueprint("resources_api", __name__)


def _register_crud_routes(url_prefix: str, service_cls, list_filter_fn=None):
    """Register uniform RESTful GET/POST/PUT/PATCH/DELETE handlers without boilerplate duplication."""
    ep = url_prefix.strip("/").replace("/", "_").replace("-", "_")

    @resources_bp.route(url_prefix, methods=["GET"], endpoint=f"{ep}_list")
    @login_required
    def list_items(_svc=service_cls, _filter=list_filter_fn):
        items = _filter() if _filter else _svc.list_all()
        return jsonify({"success": True, "items": [i.to_dict() for i in items]})

    @resources_bp.route(url_prefix, methods=["POST"], endpoint=f"{ep}_create")
    @login_required
    def create_item(_svc=service_cls):
        data = require_json_body(request.get_json(silent=True))
        item = _svc.create(data, actor_id=session.get("user_id"))
        return jsonify({"success": True, "item": item.to_dict()}), 201

    @resources_bp.route(f"{url_prefix}/<int:item_id>", methods=["GET"], endpoint=f"{ep}_get")
    @login_required
    def get_item(item_id: int, _svc=service_cls):
        item = _svc.get(item_id)
        return jsonify({"success": True, "item": item.to_dict()})

    @resources_bp.route(f"{url_prefix}/<int:item_id>", methods=["PUT", "PATCH"], endpoint=f"{ep}_update")
    @login_required
    def update_item(item_id: int, _svc=service_cls):
        data = require_json_body(request.get_json(silent=True))
        item = _svc.update(item_id, data, actor_id=session.get("user_id"))
        return jsonify({"success": True, "item": item.to_dict()})

    @resources_bp.route(f"{url_prefix}/<int:item_id>", methods=["DELETE"], endpoint=f"{ep}_delete")
    @login_required
    def delete_item(item_id: int, _svc=service_cls):
        _svc.delete(item_id, actor_id=session.get("user_id"))
        return jsonify({"success": True, "deleted_id": item_id})


_register_crud_routes("/api/facilities", FacilityService)
_register_crud_routes("/api/users", UserService)
_register_crud_routes("/api/refrigerators", RefrigeratorService)
_register_crud_routes("/api/devices", DeviceService)
_register_crud_routes(
    "/api/sensors",
    SensorService,
    lambda: SensorService.list_all(
        device_id=parse_int(request.args["device_id"], "device_id", 1)
        if request.args.get("device_id")
        else None
    ),
)
_register_crud_routes("/api/vaccines", VaccineService)
_register_crud_routes(
    "/api/storage-rules",
    StorageRuleService,
    lambda: StorageRuleService.list_all(
        vaccine_id=parse_int(request.args["vaccine_id"], "vaccine_id", 1)
        if request.args.get("vaccine_id")
        else None
    ),
)
_register_crud_routes(
    "/api/vaccine-batches",
    VaccineBatchService,
    lambda: VaccineBatchService.list_all(
        refrigerator_id=parse_int(request.args["refrigerator_id"], "refrigerator_id", 1)
        if request.args.get("refrigerator_id")
        else None
    ),
)
_register_crud_routes(
    "/api/excursions",
    ExcursionService,
    lambda: ExcursionService.list_all(
        status=request.args.get("status"),
        limit=parse_int(request.args.get("limit", "100"), "limit", 1, 500),
    ),
)
_register_crud_routes(
    "/api/risk-assessments",
    RiskAssessmentService,
    lambda: RiskAssessmentService.list_all(
        limit=parse_int(request.args.get("limit", "100"), "limit", 1, 500),
    ),
)
_register_crud_routes(
    "/api/corrective-actions",
    CorrectiveActionService,
    lambda: CorrectiveActionService.list_all(
        limit=parse_int(request.args.get("limit", "100"), "limit", 1, 500),
    ),
)


@resources_bp.route("/api/refrigerators/<int:refrig_id>/details", methods=["GET"])
@login_required
def get_refrigerator_details(refrig_id: int):
    details = RefrigeratorService.get_details(refrig_id)
    return jsonify({"success": True, **details})


@resources_bp.route("/api/risk/evaluate", methods=["GET"])
@login_required
def evaluate_cold_chain_risk():
    from services.risk_engine import ColdChainRiskEngine
    from services.telemetry_service import TelemetryService

    device_id = request.args.get("device_id")
    device = (
        DeviceService.get(parse_int(device_id, "device_id", 1))
        if device_id
        else TelemetryService.get_default_device()
    )
    assessment = ColdChainRiskEngine.evaluate(device, device.refrigerator)
    return jsonify({"success": True, "device_uid": device.device_uid, **assessment})


@resources_bp.route("/api/audit-logs", methods=["GET"])
@login_required
def list_audit_logs():
    action = request.args.get("action")
    entity_type = request.args.get("entity_type")
    limit = parse_int(request.args.get("limit", "100"), "limit", 1, 500)
    logs = AuditService.list_logs(action=action, entity_type=entity_type, limit=limit)
    return jsonify({"success": True, "items": [l.to_dict() for l in logs]})
