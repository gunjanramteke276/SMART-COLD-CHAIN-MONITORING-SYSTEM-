"""User provisioning and team listing, limited to the officer's PHCs."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import api_error
from app.core.security import hash_password, validate_password_strength
from app.models.phc import PHC
from app.models.user import Role, User, UserPHCAssignment
from app.schemas.user import UserCreateRequest
from app.services.access import assigned_phc_ids


def list_team_users(db: Session, officer: User) -> list[User]:
    phc_ids = assigned_phc_ids(db, officer.id)
    if not phc_ids:
        return []
    member_ids = select(UserPHCAssignment.user_id).where(UserPHCAssignment.phc_id.in_(phc_ids))
    stmt = select(User).where(User.id.in_(member_ids)).order_by(User.full_name)
    return list(db.scalars(stmt).unique().all())


def create_user(db: Session, officer: User, payload: UserCreateRequest) -> User:
    allowed = set(assigned_phc_ids(db, officer.id))
    requested = set(payload.phc_ids)
    if not requested or not requested.issubset(allowed):
        raise api_error(403, "PHC_FORBIDDEN", "You can assign only PHCs that are assigned to you.")

    code = payload.employee_code.strip().upper()
    if db.scalar(select(User.id).where(func.upper(User.employee_code) == code)) is not None:
        raise api_error(409, "EMPLOYEE_CODE_TAKEN", "This employee code is already in use.")

    if payload.email:
        existing_email = db.scalar(select(User.id).where(func.lower(User.email) == payload.email.lower()))
        if existing_email is not None:
            raise api_error(409, "EMAIL_TAKEN", "This email address is already in use.")

    found_phcs = db.scalars(select(PHC).where(PHC.id.in_(requested))).all()
    if len(found_phcs) != len(requested):
        raise api_error(422, "UNKNOWN_PHC", "One or more PHCs do not exist.")

    problems = validate_password_strength(
        payload.temporary_password,
        min_length=get_settings().password_min_length,
        context=[payload.employee_code, payload.full_name],
    )
    if problems:
        raise api_error(422, "WEAK_PASSWORD", " ".join(problems))

    user = User(
        employee_code=code,
        full_name=payload.full_name.strip(),
        email=str(payload.email).lower() if payload.email else None,
        role=payload.role,
        password_hash=hash_password(payload.temporary_password),
        is_active=True,
        must_change_password=True,
    )
    ordered_phc_ids = [phc.id for phc in sorted(found_phcs, key=lambda item: item.name)]
    user.phc_assignments = [
        UserPHCAssignment(phc_id=phc_id, is_primary=index == 0)
        for index, phc_id in enumerate(ordered_phc_ids)
    ]

    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def ensure_role_allowed(role: Role) -> None:
    if role not in (Role.MEDICAL_OFFICER, Role.NURSE):
        raise api_error(422, "INVALID_ROLE", "Choose Medical Officer or Nurse.")
