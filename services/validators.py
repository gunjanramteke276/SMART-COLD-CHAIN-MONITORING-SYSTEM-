"""
Centralized input validation helpers and custom domain exceptions.
"""
import math
from datetime import datetime, date


class ServiceError(Exception):
    """Base domain service exception mapped to JSON HTTP status codes."""
    status_code = 400

    def __init__(self, message: str, status_code: int | None = None, details=None):
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        self.details = details


class ValidationError(ServiceError):
    status_code = 400


class NotFoundError(ServiceError):
    status_code = 404


class ConflictError(ServiceError):
    status_code = 409


class UnauthorizedError(ServiceError):
    status_code = 401


def require_json_body(payload) -> dict:
    if not isinstance(payload, dict):
        raise ValidationError("Request body must be a valid JSON object.")
    return payload


def require_fields(data: dict, fields: list[str]):
    missing = [f for f in fields if f not in data or data[f] is None or str(data[f]).strip() == ""]
    if missing:
        raise ValidationError(f"Missing required field(s): {', '.join(missing)}")


def parse_float(value, field_name: str, min_val: float | None = None, max_val: float | None = None) -> float:
    if isinstance(value, bool):
        raise ValidationError(f"Field '{field_name}' must be a valid number.")
    try:
        num = float(value)
    except (TypeError, ValueError):
        raise ValidationError(f"Field '{field_name}' must be a valid number.")
    if math.isnan(num) or math.isinf(num):
        raise ValidationError(f"Field '{field_name}' cannot be NaN or Infinity.")
    if min_val is not None and num < min_val:
        raise ValidationError(f"Field '{field_name}' must be >= {min_val}.")
    if max_val is not None and num > max_val:
        raise ValidationError(f"Field '{field_name}' must be <= {max_val}.")
    return num


def parse_int(value, field_name: str, min_val: int | None = None, max_val: int | None = None) -> int:
    if isinstance(value, bool):
        raise ValidationError(f"Field '{field_name}' must be an integer.")
    try:
        num = int(value)
    except (TypeError, ValueError):
        raise ValidationError(f"Field '{field_name}' must be an integer.")
    if min_val is not None and num < min_val:
        raise ValidationError(f"Field '{field_name}' must be >= {min_val}.")
    if max_val is not None and num > max_val:
        raise ValidationError(f"Field '{field_name}' must be <= {max_val}.")
    return num


def parse_bool(value, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        val = value.strip().lower()
        if val in ("1", "true", "yes", "on"):
            return True
        if val in ("0", "false", "no", "off"):
            return False
    raise ValidationError(f"Invalid boolean value: {value}")


def parse_date_str(value, field_name: str) -> date:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    try:
        return datetime.strptime(str(value).strip(), "%Y-%m-%d").date()
    except (TypeError, ValueError):
        raise ValidationError(f"Field '{field_name}' must be in YYYY-MM-DD format.")


def parse_datetime_str(value, field_name: str) -> datetime:
    if isinstance(value, datetime):
        return value
    text = str(value).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    raise ValidationError(f"Field '{field_name}' must be a valid timestamp (YYYY-MM-DD HH:MM:SS).")
