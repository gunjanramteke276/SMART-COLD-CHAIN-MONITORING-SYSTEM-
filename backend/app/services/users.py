"""User provisioning and team listing, limited to the officer's PHCs."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import api_error
from app.core.security import hash_password, validate_password_strength
from app.models.phc import PHC
from app.models.user import Role, User, UserPHCAssignment
from app.schemas.auth import PasswordResetRequest, UserUpdateRequest
from app.schemas.user import UserCreateRequest
from app.services.access import assigned_phc_ids
from app.services.audit import record_audit_log
from app.services.auth import revoke_all_sessions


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


def get_team_user(db: Session, officer: User, user_id: str) -> User:
    """Return a user that shares at least one PHC with the officer."""
    user = db.get(User, user_id)
    if user is None:
        raise api_error(404, "USER_NOT_FOUND", "User not found.")
    allowed = set(assigned_phc_ids(db, officer.id))
    member_phcs = {assignment.phc_id for assignment in user.phc_assignments}
    if not member_phcs & allowed:
        raise api_error(403, "PHC_FORBIDDEN", "This user is not in your PHCs.")
    return user


def _audit_phc_id(db: Session, officer: User, user: User) -> str | None:
    member_phcs = sorted(assignment.phc_id for assignment in user.phc_assignments)
    if member_phcs:
        return member_phcs[0]
    officer_phcs = sorted(assigned_phc_ids(db, officer.id))
    return officer_phcs[0] if officer_phcs else None


def update_user(db: Session, officer: User, user_id: str, payload: UserUpdateRequest) -> User:
    """Change the name, email, active flag or PHC list of a team member."""
    user = get_team_user(db, officer, user_id)

    if user.id == officer.id and payload.is_active is False:
        raise api_error(400, "CANNOT_DEACTIVATE_SELF", "You cannot deactivate your own account.")
    if user.id == officer.id and payload.phc_ids is not None:
        raise api_error(400, "CANNOT_CHANGE_OWN_PHCS", "Ask another Medical Officer to change your PHC list.")

    previous = {
        "full_name": user.full_name,
        "email": user.email,
        "is_active": user.is_active,
        "phc_ids": sorted(assignment.phc_id for assignment in user.phc_assignments),
    }
    changed = False

    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
        changed = True

    if payload.email is not None:
        email = str(payload.email).lower()
        clash = db.scalar(
            select(User.id).where(func.lower(User.email) == email, User.id != user.id)
        )
        if clash is not None:
            raise api_error(409, "EMAIL_TAKEN", "This email address is already in use.")
        user.email = email
        changed = True

    if payload.is_active is not None and payload.is_active != user.is_active:
        user.is_active = payload.is_active
        changed = True
        if not payload.is_active:
            revoke_all_sessions(db, user.id)

    if payload.phc_ids is not None:
        allowed = set(assigned_phc_ids(db, officer.id))
        requested = set(payload.phc_ids)
        if not requested.issubset(allowed):
            raise api_error(403, "PHC_FORBIDDEN", "You can assign only PHCs that are assigned to you.")
        found = db.scalars(select(PHC).where(PHC.id.in_(requested))).all()
        if len(found) != len(requested):
            raise api_error(422, "UNKNOWN_PHC", "One or more PHCs do not exist.")
        # Remove the old rows first so the unique (user_id, phc_id) rule holds.
        user.phc_assignments.clear()
        db.flush()
        user.phc_assignments = [
            UserPHCAssignment(phc_id=phc.id, is_primary=index == 0)
            for index, phc in enumerate(sorted(found, key=lambda item: item.name))
        ]
        changed = True

    if changed:
        record_audit_log(
            db,
            user_id=officer.id,
            phc_id=_audit_phc_id(db, officer, user),
            action="USER_UPDATED",
            entity_type="user",
            entity_id=user.id,
            previous_value=previous,
            new_value={
                "full_name": user.full_name,
                "email": user.email,
                "is_active": user.is_active,
                "phc_ids": sorted(assignment.phc_id for assignment in user.phc_assignments),
            },
        )

    db.commit()
    db.refresh(user)
    return user


def reset_user_password(
    db: Session,
    officer: User,
    user_id: str,
    payload: PasswordResetRequest,
) -> User:
    """Set a new temporary password and end every open session of that user."""
    user = get_team_user(db, officer, user_id)
    if user.id == officer.id:
        raise api_error(400, "USE_CHANGE_PASSWORD", "Change your own password from your profile.")

    problems = validate_password_strength(
        payload.temporary_password,
        min_length=get_settings().password_min_length,
        context=[user.employee_code, user.full_name],
    )
    if problems:
        raise api_error(422, "WEAK_PASSWORD", " ".join(problems))

    user.password_hash = hash_password(payload.temporary_password)
    user.must_change_password = True
    user.password_changed_at = None
    revoke_all_sessions(db, user.id)

    record_audit_log(
        db,
        user_id=officer.id,
        phc_id=_audit_phc_id(db, officer, user),
        action="PASSWORD_RESET",
        entity_type="user",
        entity_id=user.id,
        reason="Temporary password set by a Medical Officer.",
    )
    db.commit()
    db.refresh(user)
    return user


def ensure_role_allowed(role: Role) -> None:
    if role not in (Role.MEDICAL_OFFICER, Role.NURSE):
        raise api_error(422, "INVALID_ROLE", "Choose Medical Officer or Nurse.")
