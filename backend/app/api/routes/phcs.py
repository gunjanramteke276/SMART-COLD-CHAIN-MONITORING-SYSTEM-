"""PHC list and detail, limited to the user's assignments."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import require_password_changed, require_phc_access
from app.api.presenters import to_phc_out
from app.db.session import get_db
from app.models.phc import PHC
from app.models.user import User
from app.schemas.auth import PHCOut
from app.services.access import assigned_phcs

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
