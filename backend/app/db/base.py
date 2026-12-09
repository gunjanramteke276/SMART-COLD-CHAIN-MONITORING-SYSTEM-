"""Declarative base and small time helpers."""

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import DeclarativeBase


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def ensure_utc(value: datetime) -> datetime:
    """SQLite returns naive datetimes. Treat them as UTC."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def model_to_dict(obj: Any) -> dict:
    return {column.name: getattr(obj, column.name) for column in obj.__table__.columns}


class Base(DeclarativeBase):
    pass
