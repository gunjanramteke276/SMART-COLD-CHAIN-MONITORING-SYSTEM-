"""Shared FastAPI dependencies: current user, role guard, PHC guard."""

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.errors import api_error
from app.core.security import InvalidTokenError, decode_access_token
from app.db.session import get_db
from app.models.user import Role, User
from app.services.access import user_has_phc

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or not credentials.credentials:
        raise api_error(401, "NOT_AUTHENTICATED", "Sign in to continue.")

    try:
        payload = decode_access_token(credentials.credentials)
    except InvalidTokenError as exc:
        raise api_error(401, "INVALID_TOKEN", str(exc)) from exc

    user = db.get(User, payload["sub"])
    if user is None or not user.is_active:
        raise api_error(401, "ACCOUNT_INACTIVE", "This account is not active.")

    return user


def require_password_changed(user: User = Depends(get_current_user)) -> User:
    """Block all normal work until the temporary password is changed."""
    if user.must_change_password:
        raise api_error(403, "PASSWORD_CHANGE_REQUIRED", "Change the temporary password first.")
    return user


def require_roles(*roles: Role):
    """Role guard. The role comes from the database, not from the token."""

    def guard(user: User = Depends(require_password_changed)) -> User:
        if user.role not in roles:
            raise api_error(403, "FORBIDDEN", "Your role cannot use this action.")
        return user

    return guard


def require_phc_access(
    phc_id: str,
    user: User = Depends(require_password_changed),
    db: Session = Depends(get_db),
) -> User:
    if not user_has_phc(db, user.id, phc_id):
        raise api_error(403, "PHC_FORBIDDEN", "You are not assigned to this PHC.")
    return user


__all__ = ["HTTPException", "get_current_user", "require_password_changed", "require_roles", "require_phc_access"]
