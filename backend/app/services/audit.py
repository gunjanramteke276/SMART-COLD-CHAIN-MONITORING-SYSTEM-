"""Audit logging service for immutable change tracking."""

import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.services.access import assigned_phc_ids


def record_audit_log(
    db: Session,
    *,
    user_id: str | None,
    phc_id: str | None,
    action: str,
    entity_type: str,
    entity_id: str,
    previous_value: dict[str, Any] | None = None,
    new_value: dict[str, Any] | None = None,
    reason: str | None = None,
) -> AuditLog:
    entry = AuditLog(
        user_id=user_id,
        phc_id=phc_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        previous_value=json.dumps(previous_value) if previous_value is not None else None,
        new_value=json.dumps(new_value) if new_value is not None else None,
        reason=reason.strip() if reason else None,
    )
    db.add(entry)
    return entry


def list_audit_logs_for_user(
    db: Session,
    user_id: str,
    *,
    entity_type: str | None = None,
    entity_id: str | None = None,
    limit: int = 100,
) -> list[AuditLog]:
    allowed_phcs = assigned_phc_ids(db, user_id)
    if not allowed_phcs:
        return []

    stmt = (
        select(AuditLog)
        .where(AuditLog.phc_id.in_(allowed_phcs))
        .order_by(AuditLog.created_at.desc())
        .limit(limit)
    )
    if entity_type is not None:
        stmt = stmt.where(AuditLog.entity_type == entity_type)
    if entity_id is not None:
        stmt = stmt.where(AuditLog.entity_id == entity_id)
    return list(db.scalars(stmt).all())
