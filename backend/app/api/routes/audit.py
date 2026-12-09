"""Audit log routes (Medical Officer only, PHC-scoped)."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.api.presenters import to_audit_log_out
from app.db.session import get_db
from app.models.user import Role, User
from app.schemas.core import AuditLogOut
from app.services.audit import list_audit_logs_for_user

router = APIRouter(prefix="/audit-logs", tags=["audit-logs"])


@router.get("", response_model=list[AuditLogOut])
def get_audit_logs(
    entity_type: str | None = Query(default=None),
    entity_id: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    officer: User = Depends(require_roles(Role.MEDICAL_OFFICER)),
    db: Session = Depends(get_db),
) -> list[AuditLogOut]:
    entries = list_audit_logs_for_user(
        db,
        officer.id,
        entity_type=entity_type,
        entity_id=entity_id,
        limit=limit,
    )
    return [to_audit_log_out(entry) for entry in entries]
