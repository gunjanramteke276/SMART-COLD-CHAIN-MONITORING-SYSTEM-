"""Vaccine batch and container inventory service with PHC-level isolation."""

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.errors import api_error
from app.db.base import utcnow
from app.models.container import Container, ContainerStatus
from app.models.inventory import ApprovalStatus, ContainerVaccineRecord, VaccineBatch
from app.models.user import Role, User
from app.models.vaccine import VaccineMaster
from app.schemas.core import InventoryCreateRequest, InventoryUpdateRequest
from app.services.access import assigned_phc_ids, user_has_phc
from app.services.audit import record_audit_log


def list_inventory_for_user(
    db: Session,
    user_id: str,
    *,
    phc_id: str | None = None,
    container_id: str | None = None,
    vaccine_id: str | None = None,
    approval_status: ApprovalStatus | None = None,
    submitted_by_id: str | None = None,
    search: str | None = None,
) -> list[ContainerVaccineRecord]:
    allowed_phcs = assigned_phc_ids(db, user_id)
    if not allowed_phcs:
        return []

    if phc_id is not None:
        if phc_id not in allowed_phcs:
            raise api_error(403, "PHC_FORBIDDEN", "You are not assigned to this PHC.")
        target_phcs = [phc_id]
    else:
        target_phcs = allowed_phcs

    stmt = (
        select(ContainerVaccineRecord)
        .join(VaccineBatch, ContainerVaccineRecord.batch_id == VaccineBatch.id)
        .join(VaccineMaster, VaccineBatch.vaccine_id == VaccineMaster.id)
        .where(ContainerVaccineRecord.phc_id.in_(target_phcs))
        .order_by(ContainerVaccineRecord.submitted_at.desc())
    )

    if container_id is not None:
        stmt = stmt.where(ContainerVaccineRecord.container_id == container_id)
    if vaccine_id is not None:
        stmt = stmt.where(VaccineBatch.vaccine_id == vaccine_id)
    if approval_status is not None:
        stmt = stmt.where(ContainerVaccineRecord.approval_status == approval_status)
    if submitted_by_id is not None:
        stmt = stmt.where(ContainerVaccineRecord.submitted_by_id == submitted_by_id)
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                VaccineMaster.name.ilike(term),
                VaccineMaster.code.ilike(term),
                VaccineBatch.batch_number.ilike(term),
            )
        )

    return list(db.scalars(stmt).all())


def get_inventory_record_for_user(db: Session, user_id: str, record_id: str) -> ContainerVaccineRecord:
    record = db.get(ContainerVaccineRecord, record_id)
    if record is None:
        raise api_error(404, "INVENTORY_RECORD_NOT_FOUND", "Inventory record not found.")
    if not user_has_phc(db, user_id, record.phc_id):
        raise api_error(403, "PHC_FORBIDDEN", "You are not assigned to this PHC.")
    return record


def create_inventory_record(
    db: Session,
    user: User,
    payload: InventoryCreateRequest,
) -> ContainerVaccineRecord:
    if not user_has_phc(db, user.id, payload.phc_id):
        raise api_error(403, "PHC_FORBIDDEN", "You are not assigned to this PHC.")

    container = db.get(Container, payload.container_id)
    if container is None:
        raise api_error(404, "CONTAINER_NOT_FOUND", "Container not found.")
    if container.phc_id != payload.phc_id:
        raise api_error(400, "CONTAINER_PHC_MISMATCH", "Container does not belong to the selected PHC.")
    if container.status == ContainerStatus.DECOMMISSIONED:
        raise api_error(400, "CONTAINER_DECOMMISSIONED", "Cannot store vaccines in a decommissioned container.")

    vaccine = db.get(VaccineMaster, payload.vaccine_id)
    if vaccine is None or not vaccine.is_active:
        raise api_error(404, "VACCINE_NOT_FOUND", "Active vaccine not found.")

    batch_num = payload.batch_number.strip().upper()
    batch = db.scalar(
        select(VaccineBatch).where(
            VaccineBatch.vaccine_id == vaccine.id,
            VaccineBatch.batch_number == batch_num,
        )
    )
    if batch is None:
        batch = VaccineBatch(
            vaccine_id=vaccine.id,
            batch_number=batch_num,
            manufacturing_date=payload.manufacturing_date,
            expiry_date=payload.expiry_date,
            doses_received=payload.quantity_doses,
            received_date=payload.received_date,
        )
        db.add(batch)
        db.flush()
    else:
        batch.doses_received += payload.quantity_doses

    is_officer = user.role == Role.MEDICAL_OFFICER
    now = utcnow()
    record = ContainerVaccineRecord(
        phc_id=payload.phc_id,
        container_id=container.id,
        batch_id=batch.id,
        quantity_doses=payload.quantity_doses,
        approval_status=ApprovalStatus.APPROVED if is_officer else ApprovalStatus.PENDING,
        submitted_by_id=user.id,
        reviewed_by_id=user.id if is_officer else None,
        notes=payload.notes.strip() if payload.notes else None,
        submitted_at=now,
        reviewed_at=now if is_officer else None,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def get_inventory_summary_for_user(db: Session, user: User) -> dict:
    """Return status counts and recent activity scoped to the user's PHCs (and own entries for nurses)."""
    submitted_by = user.id if user.role == Role.NURSE else None
    records = list_inventory_for_user(db, user.id, submitted_by_id=submitted_by)

    pending = sum(1 for r in records if r.approval_status == ApprovalStatus.PENDING)
    approved = sum(1 for r in records if r.approval_status == ApprovalStatus.APPROVED)
    rejected = sum(1 for r in records if r.approval_status == ApprovalStatus.REJECTED)
    approved_doses = sum(r.quantity_doses for r in records if r.approval_status == ApprovalStatus.APPROVED)

    return {
        "total_records": len(records),
        "pending_count": pending,
        "approved_count": approved,
        "rejected_count": rejected,
        "total_approved_doses": approved_doses,
        "recent_records": records[:6],
    }


def update_inventory_record(
    db: Session,
    user: User,
    record_id: str,
    payload: InventoryUpdateRequest,
) -> ContainerVaccineRecord:
    record = get_inventory_record_for_user(db, user.id, record_id)

    if user.role == Role.NURSE:
        if record.submitted_by_id != user.id:
            raise api_error(403, "FORBIDDEN", "You can only edit your own inventory entries.")
        if record.approval_status != ApprovalStatus.PENDING:
            raise api_error(403, "FORBIDDEN", "Only pending entries can be edited by a nurse.")

    previous = {
        "container_id": record.container_id,
        "quantity_doses": record.quantity_doses,
        "notes": record.notes,
    }

    if payload.container_id is not None:
        container = db.get(Container, payload.container_id)
        if container is None:
            raise api_error(404, "CONTAINER_NOT_FOUND", "Container not found.")
        if container.phc_id != record.phc_id:
            raise api_error(400, "CONTAINER_PHC_MISMATCH", "Container does not belong to the record's PHC.")
        record.container_id = container.id

    if payload.quantity_doses is not None:
        record.quantity_doses = payload.quantity_doses
    if payload.notes is not None:
        record.notes = payload.notes.strip() or None

    new_val = {
        "container_id": record.container_id,
        "quantity_doses": record.quantity_doses,
        "notes": record.notes,
    }
    if previous != new_val:
        record_audit_log(
            db,
            user_id=user.id,
            phc_id=record.phc_id,
            action="INVENTORY_EDITED",
            entity_type="container_vaccine_record",
            entity_id=record.id,
            previous_value=previous,
            new_value=new_val,
            reason=payload.reason,
        )

    db.commit()
    db.refresh(record)
    return record


def approve_inventory_record(
    db: Session,
    officer: User,
    record_id: str,
    reason: str | None = None,
) -> ContainerVaccineRecord:
    record = get_inventory_record_for_user(db, officer.id, record_id)
    if record.approval_status == ApprovalStatus.APPROVED:
        raise api_error(400, "ALREADY_APPROVED", "This inventory record is already approved.")

    prev_status = record.approval_status.value
    record.approval_status = ApprovalStatus.APPROVED
    record.reviewed_by_id = officer.id
    record.reviewed_at = utcnow()
    record.rejection_reason = None

    record_audit_log(
        db,
        user_id=officer.id,
        phc_id=record.phc_id,
        action="INVENTORY_APPROVED",
        entity_type="container_vaccine_record",
        entity_id=record.id,
        previous_value={"approval_status": prev_status},
        new_value={"approval_status": ApprovalStatus.APPROVED.value},
        reason=reason,
    )
    db.commit()
    db.refresh(record)
    return record


def reject_inventory_record(
    db: Session,
    officer: User,
    record_id: str,
    reason: str,
) -> ContainerVaccineRecord:
    record = get_inventory_record_for_user(db, officer.id, record_id)
    if record.approval_status == ApprovalStatus.REJECTED:
        raise api_error(400, "ALREADY_REJECTED", "This inventory record is already rejected.")

    prev_status = record.approval_status.value
    clean_reason = reason.strip()
    record.approval_status = ApprovalStatus.REJECTED
    record.reviewed_by_id = officer.id
    record.reviewed_at = utcnow()
    record.rejection_reason = clean_reason

    record_audit_log(
        db,
        user_id=officer.id,
        phc_id=record.phc_id,
        action="INVENTORY_REJECTED",
        entity_type="container_vaccine_record",
        entity_id=record.id,
        previous_value={"approval_status": prev_status},
        new_value={"approval_status": ApprovalStatus.REJECTED.value, "rejection_reason": clean_reason},
        reason=clean_reason,
    )
    db.commit()
    db.refresh(record)
    return record


def get_inventory_summary_for_user(db: Session, user: User) -> dict:
    """Return status counts and recent activity scoped to the user's PHCs (and own entries for nurses)."""
    submitted_by = user.id if user.role == Role.NURSE else None
    records = list_inventory_for_user(db, user.id, submitted_by_id=submitted_by)

    pending = sum(1 for r in records if r.approval_status == ApprovalStatus.PENDING)
    approved = sum(1 for r in records if r.approval_status == ApprovalStatus.APPROVED)
    rejected = sum(1 for r in records if r.approval_status == ApprovalStatus.REJECTED)
    approved_doses = sum(r.quantity_doses for r in records if r.approval_status == ApprovalStatus.APPROVED)

    return {
        "total_records": len(records),
        "pending_count": pending,
        "approved_count": approved,
        "rejected_count": rejected,
        "total_approved_doses": approved_doses,
        "recent_records": records[:6],
    }
