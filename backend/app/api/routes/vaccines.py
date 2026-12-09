"""Vaccine master catalogue routes."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import require_password_changed, require_roles
from app.api.presenters import to_vaccine_out
from app.db.session import get_db
from app.models.user import Role, User
from app.schemas.core import VaccineCreateRequest, VaccineOut, VaccineUpdateRequest
from app.services.vaccines import create_vaccine, get_vaccine_or_404, list_vaccines, update_vaccine

router = APIRouter(prefix="/vaccines", tags=["vaccines"])


@router.get("", response_model=list[VaccineOut])
def get_vaccines(
    active_only: bool = Query(default=False),
    _: User = Depends(require_password_changed),
    db: Session = Depends(get_db),
) -> list[VaccineOut]:
    return [to_vaccine_out(item) for item in list_vaccines(db, active_only=active_only)]


@router.get("/{vaccine_id}", response_model=VaccineOut)
def get_vaccine(
    vaccine_id: str,
    _: User = Depends(require_password_changed),
    db: Session = Depends(get_db),
) -> VaccineOut:
    return to_vaccine_out(get_vaccine_or_404(db, vaccine_id))


@router.post("", response_model=VaccineOut, status_code=status.HTTP_201_CREATED)
def add_vaccine(
    payload: VaccineCreateRequest,
    _: User = Depends(require_roles(Role.MEDICAL_OFFICER)),
    db: Session = Depends(get_db),
) -> VaccineOut:
    return to_vaccine_out(create_vaccine(db, payload))


@router.patch("/{vaccine_id}", response_model=VaccineOut)
def edit_vaccine(
    vaccine_id: str,
    payload: VaccineUpdateRequest,
    _: User = Depends(require_roles(Role.MEDICAL_OFFICER)),
    db: Session = Depends(get_db),
) -> VaccineOut:
    return to_vaccine_out(update_vaccine(db, vaccine_id, payload))
