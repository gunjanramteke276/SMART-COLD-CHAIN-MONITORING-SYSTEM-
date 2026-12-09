"""Phase 9: in-app notifications, alert escalation and the daily digest.

All text comes from fixed templates in this module. No generative AI is used.
"""

from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import api_error
from app.db.base import ensure_utc, utcnow
from app.models.alert import Alert, AlertSeverity, AlertStatus, RiskAssessment, RiskLevel
from app.models.inventory import ApprovalStatus, ContainerVaccineRecord
from app.models.notification import Notification, NotificationKind
from app.models.user import Role, User, UserPHCAssignment
from app.services.access import assigned_phc_ids

REMIND_AFTER = timedelta(minutes=30)
ESCALATE_AFTER = timedelta(minutes=60)
EXPIRY_SOON_DAYS = 30


def _label(alert: Alert) -> str:
    return alert.alert_type.value.replace("_", " ").capitalize()


def _phc_users(db: Session, phc_id: str, role: Role) -> list[User]:
    return list(
        db.scalars(
            select(User)
            .join(UserPHCAssignment, UserPHCAssignment.user_id == User.id)
            .where(
                UserPHCAssignment.phc_id == phc_id,
                User.role == role,
                User.is_active.is_(True),
            )
            .order_by(User.full_name)
        ).all()
    )


def _notify(
    db: Session,
    *,
    user_id: str,
    phc_id: str | None,
    kind: NotificationKind,
    title: str,
    body: str,
    dedupe_key: str,
    alert_id: str | None = None,
) -> Notification | None:
    """Add one notification unless the same key already exists for this user."""
    exists = db.scalar(
        select(Notification.id).where(
            Notification.user_id == user_id,
            Notification.dedupe_key == dedupe_key,
        )
    )
    if exists is not None:
        return None

    notification = Notification(
        user_id=user_id,
        phc_id=phc_id,
        alert_id=alert_id,
        kind=kind,
        title=title[:200],
        body=body[:1000],
        dedupe_key=dedupe_key,
    )
    db.add(notification)
    db.flush()
    return notification


def notify_alert_opened(db: Session, alert: Alert) -> list[Notification]:
    """Tell every nurse in the PHC about a new alert."""
    created: list[Notification] = []
    for user in _phc_users(db, alert.phc_id, Role.NURSE):
        item = _notify(
            db,
            user_id=user.id,
            phc_id=alert.phc_id,
            kind=NotificationKind.ALERT_OPENED,
            title=f"New alert: {_label(alert)}",
            body=alert.message,
            dedupe_key=f"alert:{alert.id}:OPENED",
            alert_id=alert.id,
        )
        if item is not None:
            created.append(item)
    db.commit()
    return created


def run_escalation(
    db: Session,
    *,
    phc_ids: list[str] | None = None,
    now: datetime | None = None,
) -> list[Notification]:
    """Remind nurses after 30 minutes and tell officers after 60 minutes."""
    moment = now or utcnow()
    stmt = select(Alert).where(Alert.status == AlertStatus.OPEN)
    if phc_ids is not None:
        if not phc_ids:
            return []
        stmt = stmt.where(Alert.phc_id.in_(phc_ids))

    created: list[Notification] = []
    for alert in db.scalars(stmt).all():
        age = moment - ensure_utc(alert.opened_at)
        if age < REMIND_AFTER:
            continue

        if age >= REMIND_AFTER:
            for user in _phc_users(db, alert.phc_id, Role.NURSE):
                item = _notify(
                    db,
                    user_id=user.id,
                    phc_id=alert.phc_id,
                    kind=NotificationKind.ALERT_REMINDER,
                    title=f"Reminder: {_label(alert)} still open",
                    body=(
                        f"{alert.message} The alert is still open after "
                        f"{int(age.total_seconds() // 60)} minutes. Acknowledge it and follow the actions."
                    ),
                    dedupe_key=f"alert:{alert.id}:REMINDER",
                    alert_id=alert.id,
                )
                if item is not None:
                    created.append(item)

        if age >= ESCALATE_AFTER:
            for user in _phc_users(db, alert.phc_id, Role.MEDICAL_OFFICER):
                item = _notify(
                    db,
                    user_id=user.id,
                    phc_id=alert.phc_id,
                    kind=NotificationKind.ALERT_ESCALATION,
                    title=f"Escalation: {_label(alert)} not acknowledged",
                    body=(
                        f"{alert.message} No one has acknowledged this alert after "
                        f"{int(age.total_seconds() // 60)} minutes."
                    ),
                    dedupe_key=f"alert:{alert.id}:ESCALATION",
                    alert_id=alert.id,
                )
                if item is not None:
                    created.append(item)

    db.commit()
    return created


def list_notifications_for_user(
    db: Session,
    user_id: str,
    *,
    unread_only: bool = False,
    limit: int = 50,
) -> list[Notification]:
    stmt = select(Notification).where(Notification.user_id == user_id)
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    return list(db.scalars(stmt.order_by(Notification.created_at.desc()).limit(limit)).all())


def unread_count(db: Session, user_id: str) -> int:
    return int(
        db.scalar(
            select(func.count(Notification.id)).where(
                Notification.user_id == user_id,
                Notification.is_read.is_(False),
            )
        )
        or 0
    )


def mark_read(db: Session, user_id: str, notification_id: str) -> Notification:
    notification = db.get(Notification, notification_id)
    if notification is None or notification.user_id != user_id:
        raise api_error(404, "NOTIFICATION_NOT_FOUND", "Notification not found.")
    if not notification.is_read:
        notification.is_read = True
        notification.read_at = utcnow()
        db.commit()
        db.refresh(notification)
    return notification


def mark_all_read(db: Session, user_id: str) -> int:
    rows = list(
        db.scalars(
            select(Notification).where(
                Notification.user_id == user_id,
                Notification.is_read.is_(False),
            )
        ).all()
    )
    now = utcnow()
    for row in rows:
        row.is_read = True
        row.read_at = now
    db.commit()
    return len(rows)


def build_digest(db: Session, user: User) -> dict:
    """Counts for the user's PHCs. Used by the digest preview and the digest text."""
    scope = assigned_phc_ids(db, user.id)
    if not scope:
        return {
            "open_alerts": 0,
            "critical_alerts": 0,
            "high_risk_containers": 0,
            "expiring_batches": 0,
            "unread_notifications": unread_count(db, user.id),
            "summary": "No PHC is assigned to you.",
        }

    open_alerts = int(
        db.scalar(
            select(func.count(Alert.id)).where(
                Alert.phc_id.in_(scope),
                Alert.status == AlertStatus.OPEN,
            )
        )
        or 0
    )
    critical_alerts = int(
        db.scalar(
            select(func.count(Alert.id)).where(
                Alert.phc_id.in_(scope),
                Alert.status == AlertStatus.OPEN,
                Alert.severity == AlertSeverity.CRITICAL,
            )
        )
        or 0
    )

    latest_risk = list(
        db.scalars(
            select(RiskAssessment)
            .where(RiskAssessment.phc_id.in_(scope))
            .order_by(RiskAssessment.created_at.desc())
        ).all()
    )
    seen: dict[str, RiskLevel] = {}
    for row in latest_risk:
        seen.setdefault(row.container_id, row.level)
    high_risk = sum(1 for level in seen.values() if level in (RiskLevel.HIGH, RiskLevel.CRITICAL))

    soon = utcnow().date() + timedelta(days=EXPIRY_SOON_DAYS)
    expiring = 0
    for record in db.scalars(
        select(ContainerVaccineRecord).where(
            ContainerVaccineRecord.phc_id.in_(scope),
            ContainerVaccineRecord.approval_status == ApprovalStatus.APPROVED,
        )
    ).all():
        expiry = record.batch.expiry_date
        if expiry is not None and expiry <= soon:
            expiring += 1

    summary = (
        f"Open alerts: {open_alerts} ({critical_alerts} critical). "
        f"Containers at high risk: {high_risk}. "
        f"Batches expiring within {EXPIRY_SOON_DAYS} days: {expiring}."
    )
    return {
        "open_alerts": open_alerts,
        "critical_alerts": critical_alerts,
        "high_risk_containers": high_risk,
        "expiring_batches": expiring,
        "unread_notifications": unread_count(db, user.id),
        "summary": summary,
    }


def send_daily_digest(db: Session, user: User, *, today: date | None = None) -> Notification:
    """Create one digest notification per user per day."""
    day = today or utcnow().date()
    digest = build_digest(db, user)
    notification = _notify(
        db,
        user_id=user.id,
        phc_id=None,
        kind=NotificationKind.DAILY_DIGEST,
        title=f"Daily digest for {day.isoformat()}",
        body=digest["summary"],
        dedupe_key=f"digest:{day.isoformat()}",
    )
    db.commit()
    if notification is None:
        raise api_error(409, "DIGEST_ALREADY_SENT", "The digest for today is already sent.")
    db.refresh(notification)
    return notification
