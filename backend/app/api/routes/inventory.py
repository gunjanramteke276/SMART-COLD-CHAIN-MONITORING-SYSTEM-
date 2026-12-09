"""Vaccine inventory routes."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import require_password_changed, require_roles
from app.api.presenters import to_inventory_out
from app.db.session import get_db
from app.models.inventory import ApprovalStatus
from app.models.user import Role, User
from app.schemas.core import (
    InventoryApproveRequest,
    InventoryCreateRequest,
    InventoryRecordOut,
    InventoryRejectRequest,
    InventorySummaryOut,
    InventoryUpdateRequest,
)
from app.services.inventory import (
    approve_inventory_record,
    create_inventory_record,
    get_inventory_record_for_user,
    get_inventory_summary_for_user,
    list_inventory_for_user,
    reject_inventory_record,
    update_inventory_record,
)

router = APIRouter(prefix="/inventory", tags=["inventory"])


@router.get("", response_model=list[InventoryRecordOut])
def get_inventory(
    phc_id: str | None = Query(default=None),
    container_id: str | None = Query(default=None),
    vaccine_id: str | None = Query(default=None),
    approval_status: ApprovalStatus | None = Query(default=None),
    mine: bool = Query(default=False),
    search: str | None = Query(default=None, max_length=100),
    user: User = Depends(require_password_changed),
    db: Session = Depends(get_db),
) -> list[InventoryRecordOut]:
    items = list_inventory_for_user(
        db,
        user.id,
        phc_id=phc_id,
        container_id=container_id,
        vaccine_id=vaccine_id,
        approval_status=approval_status,
        submitted_by_id=user.id if mine else None,
        search=search,
    )
    return [to_inventory_out(item) for item in items]


@router.get("/summary", response_model=InventorySummaryOut)
def get_inventory_summary(
    user: User = Depends(require_password_changed),
    db: Session = Depends(get_db),
) -> InventorySummaryOut:
    summary = get_inventory_summary_for_user(db, user)
    return InventorySummaryOut(
        total_records=summary["total_records"],
        pending_count=summary["pending_count"],
        approved_count=summary["approved_count"],
        rejected_count=summary["rejected_count"],
        total_approved_doses=summary["total_approved_doses"],
        recent_records=[to_inventory_out(r) for r in summary["recent_records"]],
    )


@router.get("/{record_id}", response_model=InventoryRecordOut)
def get_inventory_record(
    record_id: str,
    user: User = Depends(require_password_changed),
    db: Session = Depends(get_db),
) -> InventoryRecordOut:
    return to_inventory_out(get_inventory_record_for_user(db, user.id, record_id))


@router.post("", response_model=InventoryRecordOut, status_code=status.HTTP_201_CREATED)
def add_inventory_record(
    payload: InventoryCreateRequest,
    user: User = Depends(require_password_changed),
    db: Session = Depends(get_db),
) -> InventoryRecordOut:
    return to_inventory_out(create_inventory_record(db, user, payload))


@router.patch("/{record_id}", response_model=InventoryRecordOut)
def edit_inventory_record(
    record_id: str,
    payload: InventoryUpdateRequest,
    user: User = Depends(require_password_changed),
    db: Session = Depends(get_db),
) -> InventoryRecordOut:
    return to_inventory_out(update_inventory_record(db, user, record_id, payload))


@router.post("/{record_id}/approve", response_model=InventoryRecordOut)
def approve_record(
    record_id: str,
    payload: InventoryApproveRequest | None = None,
    officer: User = Depends(require_roles(Role.MEDICAL_OFFICER)),
    db: Session = Depends(get_db),
) -> InventoryRecordOut:
    reason = payload.reason if payload else None
    return to_inventory_out(approve_inventory_record(db, officer, record_id, reason=reason))


@router.post("/{record_id}/reject", response_model=InventoryRecordOut)
def reject_record(
    record_id: str,
    payload: InventoryRejectRequest,
    officer: User = Depends(require_roles(Role.MEDICAL_OFFICER)),
    db: Session = Depends(get_db),
) -> InventoryRecordOut:
    return to_inventory_out(reject_inventory_record(db, officer, record_id, reason=payload.reason))
