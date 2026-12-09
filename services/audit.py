"""Audit trail helper."""
from flask import request

from database.models import AuditLog, now
from extensions import db


def log(action: str, entity_type: str, entity_id: int | None = None,
        user_id: int | None = None, details: str | None = None,
        commit: bool = True) -> AuditLog:
    entry = AuditLog(
        user_id=user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details,
        ip_address=request.remote_addr if request else None,
        created_at=now(),
    )
    db.session.add(entry)
    if commit:
        db.session.commit()
    return entry
