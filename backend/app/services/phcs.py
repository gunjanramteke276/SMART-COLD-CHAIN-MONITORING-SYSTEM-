"""PHC management service."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import api_error
from app.models.phc import PHC
from app.models.user import User, UserPHCAssignment
from app.schemas.core import PHCCreateRequest, PHCUpdateRequest


def create_phc(db: Session, payload: PHCCreateRequest, creator: User) -> PHC:
    """Create a PHC and automatically assign its creating medical officer."""
    code = payload.code.strip().upper()
    existing = db.scalar(select(PHC).where(PHC.code == code))
    if existing is not None:
        raise api_error(409, "PHC_CODE_EXISTS", f"PHC code '{code}' already exists.")

    phc = PHC(
        code=code,
        name=payload.name.strip(),
        district=payload.district.strip(),
        state=payload.state.strip(),
        address=payload.address.strip() if payload.address else None,
        contact_phone=payload.contact_phone.strip() if payload.contact_phone else None,
        is_active=True,
    )
    db.add(phc)
    db.flush()
    db.add(UserPHCAssignment(user_id=creator.id, phc_id=phc.id, is_primary=False))
    db.commit()
    db.refresh(phc)
    return phc


def update_phc(db: Session, phc_id: str, payload: PHCUpdateRequest) -> PHC:
    phc = db.get(PHC, phc_id)
    if phc is None:
        raise api_error(404, "PHC_NOT_FOUND", "PHC not found.")

    if payload.name is not None:
        phc.name = payload.name.strip()
    if payload.district is not None:
        phc.district = payload.district.strip()
    if payload.state is not None:
        phc.state = payload.state.strip()
    if payload.address is not None:
        phc.address = payload.address.strip() or None
    if payload.contact_phone is not None:
        phc.contact_phone = payload.contact_phone.strip() or None
    if payload.is_active is not None:
        phc.is_active = payload.is_active

    db.commit()
    db.refresh(phc)
    return phc
