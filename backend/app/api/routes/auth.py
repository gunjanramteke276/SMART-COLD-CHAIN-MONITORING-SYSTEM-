"""Login, refresh, logout, profile and forced password change."""

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.presenters import to_me, to_token_pair
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import ChangePasswordRequest, LoginRequest, MeResponse, RefreshRequest, TokenPair
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.post("/login", response_model=TokenPair)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)) -> TokenPair:
    user = auth_service.authenticate(db, payload.employee_code, payload.password)
    access, refresh, expires_in = auth_service.issue_token_pair(
        db,
        user,
        user_agent=request.headers.get("user-agent"),
        ip_address=_client_ip(request),
    )
    return to_token_pair(db, user, access, refresh, expires_in)


@router.post("/refresh", response_model=TokenPair)
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)) -> TokenPair:
    user, access, new_refresh, expires_in = auth_service.rotate_refresh_token(db, payload.refresh_token)
    return to_token_pair(db, user, access, new_refresh, expires_in)


@router.post("/logout", status_code=204)
def logout(payload: RefreshRequest, db: Session = Depends(get_db)) -> Response:
    auth_service.revoke_refresh_token(db, payload.refresh_token)
    return Response(status_code=204)


@router.get("/me", response_model=MeResponse)
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> MeResponse:
    return to_me(db, user)


@router.post("/change-password", response_model=TokenPair)
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TokenPair:
    auth_service.change_password(db, user, payload.current_password, payload.new_password)
    access, refresh, expires_in = auth_service.issue_token_pair(
        db,
        user,
        user_agent=request.headers.get("user-agent"),
        ip_address=_client_ip(request),
    )
    return to_token_pair(db, user, access, refresh, expires_in)
