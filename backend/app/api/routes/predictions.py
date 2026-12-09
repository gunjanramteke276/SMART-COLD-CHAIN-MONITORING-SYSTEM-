"""AI/ML prediction routes."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import require_password_changed, require_roles
from app.api.presenters import to_prediction_out
from app.db.session import get_db
from app.models.user import Role, User
from app.schemas.core import MLPredictionOut
from app.services.ml_predictor import list_predictions_for_user, run_predictions_for_user

router = APIRouter(prefix="/predictions", tags=["predictions"])


@router.get("", response_model=list[MLPredictionOut])
def get_predictions(
    phc_id: str | None = Query(default=None),
    container_id: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    user: User = Depends(require_password_changed),
    db: Session = Depends(get_db),
) -> list[MLPredictionOut]:
    rows = list_predictions_for_user(db, user.id, phc_id=phc_id, container_id=container_id, limit=limit)
    return [to_prediction_out(r) for r in rows]


@router.post("/run", response_model=list[MLPredictionOut], status_code=status.HTTP_201_CREATED)
def trigger_predictions(
    phc_id: str | None = Query(default=None),
    container_id: str | None = Query(default=None),
    horizon_minutes: int = Query(default=60, ge=15, le=360),
    officer: User = Depends(require_roles(Role.MEDICAL_OFFICER)),
    db: Session = Depends(get_db),
) -> list[MLPredictionOut]:
    rows = run_predictions_for_user(
        db,
        officer.id,
        phc_id=phc_id,
        container_id=container_id,
        horizon_minutes=horizon_minutes,
    )
    return [to_prediction_out(r) for r in rows]
