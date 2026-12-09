"""PHC access checks. Every PHC-scoped action goes through this module."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.phc import PHC
from app.models.user import UserPHCAssignment


def assigned_phc_ids(db: Session, user_id: str) -> list[str]:
    stmt = select(UserPHCAssignment.phc_id).where(UserPHCAssignment.user_id == user_id)
    return list(db.scalars(stmt).all())


def assigned_phcs(db: Session, user_id: str) -> list[PHC]:
    stmt = (
        select(PHC)
        .join(UserPHCAssignment, UserPHCAssignment.phc_id == PHC.id)
        .where(UserPHCAssignment.user_id == user_id)
        .order_by(PHC.name)
    )
    return list(db.scalars(stmt).all())


def user_has_phc(db: Session, user_id: str, phc_id: str) -> bool:
    stmt = select(UserPHCAssignment.id).where(
        UserPHCAssignment.user_id == user_id,
        UserPHCAssignment.phc_id == phc_id,
    )
    return db.scalar(stmt) is not None
