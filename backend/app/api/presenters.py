"""Turn ORM objects into API response models."""

from sqlalchemy.orm import Session

from app.models.phc import PHC
from app.models.user import User
from app.schemas.auth import MeResponse, PHCOut, TokenPair, UserOut
from app.services.access import assigned_phcs


def to_user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        employee_code=user.employee_code,
        full_name=user.full_name,
        email=user.email,
        role=user.role,
        is_active=user.is_active,
        must_change_password=user.must_change_password,
        phc_ids=[assignment.phc_id for assignment in user.phc_assignments],
    )


def to_phc_out(phc: PHC) -> PHCOut:
    return PHCOut.model_validate(phc)


def to_me(db: Session, user: User) -> MeResponse:
    return MeResponse(
        user=to_user_out(user),
        phcs=[to_phc_out(phc) for phc in assigned_phcs(db, user.id)],
    )


def to_token_pair(
    db: Session,
    user: User,
    access_token: str,
    refresh_token: str,
    expires_in: int,
) -> TokenPair:
    return TokenPair(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=expires_in,
        must_change_password=user.must_change_password,
        user=to_user_out(user),
    )
