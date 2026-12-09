"""Authentication service: login, token rotation, password change."""

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import api_error
from app.core.security import (
    DUMMY_HASH,
    create_access_token,
    hash_password,
    hash_refresh_token,
    new_refresh_token,
    refresh_token_expiry,
    validate_password_strength,
    verify_password,
)
from app.db.base import ensure_utc, utcnow
from app.models.token import RefreshToken
from app.models.user import User
from app.services.access import assigned_phc_ids


def find_user_by_code(db: Session, employee_code: str) -> User | None:
    code = employee_code.strip().upper()
    stmt = select(User).where(func.upper(User.employee_code) == code)
    return db.scalars(stmt).first()


def authenticate(db: Session, employee_code: str, password: str) -> User:
    user = find_user_by_code(db, employee_code)
    if user is None:
        # Keep the response time similar to a wrong password.
        verify_password(password, DUMMY_HASH)
        raise api_error(401, "INVALID_CREDENTIALS", "Employee code or password is not correct.")

    is_valid, needs_rehash = verify_password(password, user.password_hash)
    if not is_valid:
        raise api_error(401, "INVALID_CREDENTIALS", "Employee code or password is not correct.")
    if not user.is_active:
        raise api_error(403, "ACCOUNT_INACTIVE", "This account is not active. Contact your Medical Officer.")

    if needs_rehash:
        user.password_hash = hash_password(password)
    user.last_login_at = utcnow()
    db.commit()
    return user


def issue_token_pair(
    db: Session,
    user: User,
    *,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> tuple[str, str, int]:
    """Return (access_token, refresh_token, access_lifetime_seconds)."""
    settings = get_settings()
    access_token, expires_in = create_access_token(
        user_id=user.id,
        role=user.role.value,
        phc_ids=assigned_phc_ids(db, user.id),
    )
    raw_refresh = new_refresh_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_refresh_token(raw_refresh),
            expires_at=refresh_token_expiry(),
            user_agent=(user_agent or "")[:255] or None,
            ip_address=(ip_address or "")[:45] or None,
        )
    )
    db.commit()
    return access_token, raw_refresh, expires_in


def revoke_all_sessions(db: Session, user_id: str) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )
    db.commit()


def rotate_refresh_token(db: Session, raw_refresh: str) -> tuple[User, str, str, int]:
    """Use a refresh token once. Return (user, access, new_refresh, expires_in)."""
    token = db.scalars(
        select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(raw_refresh))
    ).first()
    if token is None:
        raise api_error(401, "INVALID_REFRESH_TOKEN", "Sign in again.")

    if token.revoked_at is not None:
        # A used token came back. Treat it as theft and end all sessions.
        revoke_all_sessions(db, token.user_id)
        raise api_error(401, "INVALID_REFRESH_TOKEN", "Sign in again.")

    if ensure_utc(token.expires_at) <= utcnow():
        raise api_error(401, "INVALID_REFRESH_TOKEN", "Sign in again.")

    user = db.get(User, token.user_id)
    if user is None or not user.is_active:
        raise api_error(401, "INVALID_REFRESH_TOKEN", "Sign in again.")

    token.revoked_at = utcnow()
    db.commit()

    access_token, new_refresh, expires_in = issue_token_pair(db, user)
    return user, access_token, new_refresh, expires_in


def revoke_refresh_token(db: Session, raw_refresh: str) -> None:
    token = db.scalars(
        select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(raw_refresh))
    ).first()
    if token is not None and token.revoked_at is None:
        token.revoked_at = utcnow()
        db.commit()


def change_password(db: Session, user: User, current_password: str, new_password: str) -> None:
    settings = get_settings()

    is_valid, _ = verify_password(current_password, user.password_hash)
    if not is_valid:
        raise api_error(400, "INVALID_CURRENT_PASSWORD", "The current password is not correct.")

    same_password, _ = verify_password(new_password, user.password_hash)
    if same_password:
        raise api_error(422, "PASSWORD_REUSED", "Choose a password you did not use before.")

    problems = validate_password_strength(
        new_password,
        min_length=settings.password_min_length,
        context=[user.full_name, user.employee_code],
    )
    if problems:
        raise api_error(422, "WEAK_PASSWORD", " ".join(problems))

    user.password_hash = hash_password(new_password)
    user.must_change_password = False
    user.password_changed_at = utcnow()
    db.commit()

    # Old sessions must not live on after a password change.
    revoke_all_sessions(db, user.id)
