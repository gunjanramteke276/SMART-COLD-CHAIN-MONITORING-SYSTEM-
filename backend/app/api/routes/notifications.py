"""Notification, escalation and digest routes (PHC-scoped)."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_password_changed, require_roles
from app.api.presenters import to_notification_out
from app.db.session import get_db
from app.models.user import Role, User
from app.schemas.core import NotificationDigestOut, NotificationOut, UnreadCountOut
from app.services.notifications import (
    build_digest,
    list_notifications_for_user,
    mark_all_read,
    mark_read,
    run_escalation,
    send_daily_digest,
    unread_count,
)

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=list[NotificationOut])
def get_notifications(
    unread_only: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=200),
    user: User = Depends(require_password_changed),
    db: Session = Depends(get_db),
) -> list[NotificationOut]:
    rows = list_notifications_for_user(db, user.id, unread_only=unread_only, limit=limit)
    return [to_notification_out(row) for row in rows]


@router.get("/unread-count", response_model=UnreadCountOut)
def get_unread_count(
    user: User = Depends(require_password_changed),
    db: Session = Depends(get_db),
) -> UnreadCountOut:
    return UnreadCountOut(count=unread_count(db, user.id))


@router.post("/read-all", response_model=UnreadCountOut)
def read_all(
    user: User = Depends(require_password_changed),
    db: Session = Depends(get_db),
) -> UnreadCountOut:
    mark_all_read(db, user.id)
    return UnreadCountOut(count=unread_count(db, user.id))


@router.get("/digest", response_model=NotificationDigestOut)
def get_digest(
    user: User = Depends(require_password_changed),
    db: Session = Depends(get_db),
) -> NotificationDigestOut:
    return NotificationDigestOut(**build_digest(db, user))


@router.post("/digest", response_model=NotificationOut)
def send_digest(
    user: User = Depends(require_password_changed),
    db: Session = Depends(get_db),
) -> NotificationOut:
    return to_notification_out(send_daily_digest(db, user))


@router.post("/escalate", response_model=list[NotificationOut])
def escalate(
    officer: User = Depends(require_roles(Role.MEDICAL_OFFICER)),
    db: Session = Depends(get_db),
) -> list[NotificationOut]:
    return [to_notification_out(row) for row in run_escalation(db)]


@router.post("/{notification_id}/read", response_model=NotificationOut)
def read_one(
    notification_id: str,
    user: User = Depends(require_password_changed),
    db: Session = Depends(get_db),
) -> NotificationOut:
    return to_notification_out(mark_read(db, user.id, notification_id))
