"""
Audit Logging Service for tracking user & system actions.
"""
from flask import request, has_request_context
from extensions import db
from database.models import AuditLog, current_ts


class AuditService:
    @staticmethod
    def log(
        action: str,
        entity_type: str,
        entity_id: int | None = None,
        user_id: int | None = None,
        details: str | None = None,
        commit: bool = True,
    ) -> AuditLog:
        ip_addr = None
        if has_request_context():
            ip_addr = request.remote_addr

        entry = AuditLog(
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details=details,
            ip_address=ip_addr,
            created_at=current_ts(),
        )
        db.session.add(entry)
        if commit:
            db.session.commit()
        return entry

    @staticmethod
    def list_logs(action: str | None = None, entity_type: str | None = None, limit: int = 100):
        query = AuditLog.query
        if action:
            query = query.filter(AuditLog.action == action)
        if entity_type:
            query = query.filter(AuditLog.entity_type == entity_type)
        return query.order_by(AuditLog.id.desc()).limit(limit).all()
