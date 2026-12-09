"""Password hashing, password policy, access tokens and refresh tokens."""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Iterable
from uuid import uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.config import get_settings

ALGORITHM = "HS256"
ISSUER = "coldchain-api"
AUDIENCE = "coldchain-web"

_hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2)
# Used to keep the login time similar when the employee code does not exist.
DUMMY_HASH = _hasher.hash("dummy-password-for-timing-only")

COMMON_PASSWORDS = {
    "password",
    "password1",
    "password123",
    "passw0rd",
    "qwerty123",
    "letmein123",
    "welcome123",
    "admin12345",
    "changeme123",
    "coldchain",
    "coldchain123",
}


class InvalidTokenError(Exception):
    """Raised when an access token cannot be trusted."""


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> tuple[bool, bool]:
    """Return (is_valid, needs_rehash)."""
    try:
        _hasher.verify(password_hash, password)
        return True, _hasher.check_needs_rehash(password_hash)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False, False


def validate_password_strength(
    password: str,
    *,
    min_length: int,
    context: Iterable[str] = (),
) -> list[str]:
    """Return a list of problems. An empty list means the password is usable."""
    problems: list[str] = []
    if len(password) < min_length:
        problems.append(f"Use at least {min_length} characters.")
    if len(password) > 128:
        problems.append("Use no more than 128 characters.")
    if not any(char.isupper() for char in password):
        problems.append("Add at least one capital letter.")
    if not any(char.islower() for char in password):
        problems.append("Add at least one small letter.")
    if not any(char.isdigit() for char in password):
        problems.append("Add at least one number.")
    if not any(not char.isalnum() for char in password):
        problems.append("Add at least one symbol.")
    if password.strip() != password:
        problems.append("Remove spaces at the start or end.")
    if password.lower() in COMMON_PASSWORDS:
        problems.append("This password is too common.")
    lowered = password.lower()
    for value in context:
        value = (value or "").strip().lower()
        if len(value) >= 4 and value in lowered:
            problems.append("Do not use your name or employee code in the password.")
            break
    return problems


def create_access_token(*, user_id: str, role: str, phc_ids: list[str]) -> tuple[str, int]:
    """Return (token, lifetime_in_seconds)."""
    settings = get_settings()
    expires_in = settings.access_token_minutes * 60
    now = datetime.now(timezone.utc)
    payload = {
        "iss": ISSUER,
        "aud": AUDIENCE,
        "sub": user_id,
        "role": role,
        "phc_ids": phc_ids,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=expires_in)).timestamp()),
        "jti": uuid4().hex,
    }
    token = jwt.encode(payload, settings.signing_key, algorithm=ALGORITHM)
    return token, expires_in


def decode_access_token(token: str) -> dict:
    try:
        payload = jwt.decode(
            token,
            get_settings().signing_key,
            algorithms=[ALGORITHM],
            audience=AUDIENCE,
            issuer=ISSUER,
            leeway=5,
        )
    except jwt.PyJWTError as exc:
        raise InvalidTokenError("The access token is invalid or expired.") from exc
    if payload.get("type") != "access" or not payload.get("sub"):
        raise InvalidTokenError("The access token is not valid.")
    return payload


def new_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def hash_refresh_token(raw_token: str) -> str:
    """Refresh tokens are stored as SHA-256 digests, never in plain text."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def refresh_token_expiry() -> datetime:
    return datetime.now(timezone.utc) + timedelta(days=get_settings().refresh_token_days)
