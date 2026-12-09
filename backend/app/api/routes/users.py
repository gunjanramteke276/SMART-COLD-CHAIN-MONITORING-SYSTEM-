"""User provisioning. Only a Medical Officer can use these routes."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.api.presenters import to_user_out
from app.db.session import get_db
from app.models.user import Role, User
from app.schemas.auth import PasswordResetRequest, UserCreateRequest, UserOut, UserUpdateRequest
from app.services import users as users_service

router = APIRouter(prefix="/users", tags=["users"])

officer_only = require_roles(Role.MEDICAL_OFFICER)


@router.get("", response_model=list[UserOut])
def list_users(
    officer: User = Depends(officer_only),
    db: Session = Depends(get_db),
) -> list[UserOut]:
    return [to_user_out(user) for user in users_service.list_team_users(db, officer)]


@router.post("", response_model=UserOut, status_code=201)
def create_user(
    payload: UserCreateRequest,
    officer: User = Depends(officer_only),
    db: Session = Depends(get_db),
) -> UserOut:
    users_service.ensure_role_allowed(payload.role)
    user = users_service.create_user(db, officer, payload)
    return to_user_out(user)


@router.patch("/{user_id}", response_model=UserOut)
def update_user(
    user_id: str,
    payload: UserUpdateRequest,
    officer: User = Depends(officer_only),
    db: Session = Depends(get_db),
) -> UserOut:
    return to_user_out(users_service.update_user(db, officer, user_id, payload))


@router.post("/{user_id}/reset-password", response_model=UserOut)
def reset_password(
    user_id: str,
    payload: PasswordResetRequest,
    officer: User = Depends(officer_only),
    db: Session = Depends(get_db),
) -> UserOut:
    return to_user_out(users_service.reset_user_password(db, officer, user_id, payload))
