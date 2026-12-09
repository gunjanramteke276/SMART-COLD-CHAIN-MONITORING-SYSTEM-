"""PHC list, detail, and management endpoints."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import require_password_changed, require_phc_access, require_roles
from app.api.presenters import to_phc_out
from app.db.session import get_db
from app.models.phc import PHC
from app.models.user import Role, User
from app.schemas.auth import PHCOut
from app.schemas.core import PHCCreateRequest, PHCUpdateRequest
from app.services.access import assigned_phcs
from app.services.phcs import create_phc, update_phc

router = APIRouter(prefix="/phcs", tags=["phcs"])


@router.get("", response_model=list[PHCOut])
def list_phcs(
    user: User = Depends(require_password_changed),
    db: Session = Depends(get_db),
) -> list[PHCOut]:
    return [to_phc_out(phc) for phc in assigned_phcs(db, user.id)]


@router.get("/{phc_id}", response_model=PHCOut)
def get_phc(
    phc_id: str,
    _: User = Depends(require_phc_access),
    db: Session = Depends(get_db),
) -> PHCOut:
    phc = db.get(PHC, phc_id)
    return to_phc_out(phc)


@router.post("", response_model=PHCOut, status_code=status.HTTP_201_CREATED)
def add_phc(
    payload: PHCCreateRequest,
    officer: User = Depends(require_roles(Role.MEDICAL_OFFICER)),
    db: Session = Depends(get_db),
) -> PHCOut:
    return to_phc_out(create_phc(db, payload, officer))


@router.patch("/{phc_id}", response_model=PHCOut)
def edit_phc(
    phc_id: str,
    payload: PHCUpdateRequest,
    _: User = Depends(require_roles(Role.MEDICAL_OFFICER)),
    __: User = Depends(require_phc_access),
    db: Session = Depends(get_db),
) -> PHCOut:
    return to_phc_out(update_phc(db, phc_id, payload))
