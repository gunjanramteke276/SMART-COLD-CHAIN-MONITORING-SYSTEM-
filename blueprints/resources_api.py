"""CRUD endpoints for facilities, devices, refrigerators, vaccines and stock."""
from flask import Blueprint, jsonify, request, session

from blueprints.auth import login_required
from database.models import (
    Alert,
    Device,
    Refrigerator,
    Telemetry,
    TemperatureExcursion,
    VaccineBatch,
)
from services.audit import log as audit_log
from services.crud import (
    DeviceCrud,
    FacilityCrud,
    RefrigeratorCrud,
    StorageRuleCrud,
    VaccineBatchCrud,
    VaccineCrud,
)
from services.errors import ValidationError

resources_bp = Blueprint("resources_api", __name__)

RESOURCES = [
    ("facilities", "/api/facilities", FacilityCrud),
    ("devices", "/api/devices", DeviceCrud),
    ("refrigerators", "/api/refrigerators", RefrigeratorCrud),
    ("vaccines", "/api/vaccines", VaccineCrud),
    ("storage_rules", "/api/storage-rules", StorageRuleCrud),
    ("vaccine_batches", "/api/vaccine-batches", VaccineBatchCrud),
]


def _views(service):
    """Build the five handlers for one resource."""

    def list_items():
        return jsonify({
            "success": True,
            "items": [item.to_dict() for item in service.list_all()],
        })

    def create_item():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            raise ValidationError("Request body must be a JSON object.")
        item = service.create(data)
        audit_log(
            action="CREATE",
            entity_type=service.model.__name__,
            entity_id=item.id,
            user_id=session.get("user_id"),
            details=f"Created {service.model.__name__} #{item.id}.",
        )
        return jsonify({"success": True, "item": item.to_dict()}), 201

    def get_item(item_id: int):
        return jsonify({"success": True, "item": service.get(item_id).to_dict()})

    def update_item(item_id: int):
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            raise ValidationError("Request body must be a JSON object.")
        item = service.update(item_id, data)
        audit_log(
            action="UPDATE",
            entity_type=service.model.__name__,
            entity_id=item.id,
            user_id=session.get("user_id"),
            details=f"Updated {service.model.__name__} #{item.id}.",
        )
        return jsonify({"success": True, "item": item.to_dict()})

    def delete_item(item_id: int):
        service.delete(item_id)
        audit_log(
            action="DELETE",
            entity_type=service.model.__name__,
            entity_id=item_id,
            user_id=session.get("user_id"),
            details=f"Deleted {service.model.__name__} #{item_id}.",
        )
        return jsonify({"success": True, "deleted_id": item_id})

    return list_items, create_item, get_item, update_item, delete_item


for slug, prefix, crud in RESOURCES:
    list_items, create_item, get_item, update_item, delete_item = _views(crud)
    resources_bp.add_url_rule(prefix, f"{slug}_list", login_required(list_items), methods=["GET"])
    resources_bp.add_url_rule(prefix, f"{slug}_create", login_required(create_item), methods=["POST"])
    resources_bp.add_url_rule(
        f"{prefix}/<int:item_id>", f"{slug}_get", login_required(get_item), methods=["GET"]
    )
    resources_bp.add_url_rule(
        f"{prefix}/<int:item_id>",
        f"{slug}_update",
        login_required(update_item),
        methods=["PUT", "PATCH"],
    )
    resources_bp.add_url_rule(
        f"{prefix}/<int:item_id>",
        f"{slug}_delete",
        login_required(delete_item),
        methods=["DELETE"],
    )


@resources_bp.route("/api/refrigerators/<int:refrigerator_id>/details", methods=["GET"])
@login_required
def refrigerator_details(refrigerator_id: int):
    refrigerator = RefrigeratorCrud.get(refrigerator_id)

    latest = (
        Telemetry.query.filter_by(refrigerator_id=refrigerator.id)
        .order_by(Telemetry.recorded_at.desc(), Telemetry.id.desc())
        .first()
    )
    devices = Device.query.filter_by(refrigerator_id=refrigerator.id).all()
    batches = VaccineBatch.query.filter_by(refrigerator_id=refrigerator.id).all()
    active_alerts = (
        Alert.query.filter_by(refrigerator_id=refrigerator.id, acknowledged=False)
        .order_by(Alert.triggered_at.desc())
        .all()
    )
    open_excursions = TemperatureExcursion.query.filter_by(
        refrigerator_id=refrigerator.id, status="Open"
    ).count()

    return jsonify({
        "success": True,
        "refrigerator": refrigerator.to_dict(),
        "latest_telemetry": latest.to_dict() if latest else None,
        "devices": [device.to_dict() for device in devices],
        "vaccine_batches": [batch.to_dict() for batch in batches],
        "active_alerts": [alert.to_dict() for alert in active_alerts],
        "open_excursions_count": open_excursions,
    })
