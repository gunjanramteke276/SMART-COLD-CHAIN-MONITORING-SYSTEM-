"""Alert, risk and precautionary action routes (PHC-scoped)."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_password_changed, require_roles
from app.api.presenters import to_action_out, to_alert_out, to_risk_out
from app.db.session import get_db
from app.models.alert import AlertSeverity, AlertStatus
from app.models.user import Role, User
from app.schemas.core import AlertOut, PrecautionaryActionOut, RiskAssessmentOut
from app.services.alerts import (
    acknowledge_alert,
    complete_action,
    get_alert_for_user,
    get_risk_for_container,
    list_alerts_for_user,
    list_latest_risk_for_user,
    run_evaluation_for_user,
)

router = APIRouter(tags=["alerts"])


@router.get("/alerts", response_model=list[AlertOut])
def get_alerts(
    phc_id: str | None = Query(default=None),
    container_id: str | None = Query(default=None),
    alert_status: AlertStatus | None = Query(default=None, alias="status"),
    severity: AlertSeverity | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    user: User = Depends(require_password_changed),
    db: Session = Depends(get_db),
) -> list[AlertOut]:
    rows = list_alerts_for_user(
        db,
        user.id,
        phc_id=phc_id,
        container_id=container_id,
        status=alert_status,
        severity=severity,
        limit=limit,
    )
    return [to_alert_out(row) for row in rows]


@router.post("/alerts/evaluate", response_model=list[RiskAssessmentOut])
def evaluate_alerts(
    phc_id: str | None = Query(default=None),
    officer: User = Depends(require_roles(Role.MEDICAL_OFFICER)),
    db: Session = Depends(get_db),
) -> list[RiskAssessmentOut]:
    rows = run_evaluation_for_user(db, officer.id, phc_id=phc_id)
    return [to_risk_out(row) for row in rows]


@router.get("/alerts/{alert_id}", response_model=AlertOut)
def get_alert(
    alert_id: str,
    user: User = Depends(require_password_changed),
    db: Session = Depends(get_db),
) -> AlertOut:
    return to_alert_out(get_alert_for_user(db, user.id, alert_id))


@router.post("/alerts/{alert_id}/acknowledge", response_model=AlertOut)
def acknowledge(
    alert_id: str,
    user: User = Depends(require_password_changed),
    db: Session = Depends(get_db),
) -> AlertOut:
    return to_alert_out(acknowledge_alert(db, user.id, alert_id))


@router.get("/alerts/{alert_id}/actions", response_model=list[PrecautionaryActionOut])
def get_alert_actions(
    alert_id: str,
    user: User = Depends(require_password_changed),
    db: Session = Depends(get_db),
) -> list[PrecautionaryActionOut]:
    alert = get_alert_for_user(db, user.id, alert_id)
    return [to_action_out(action) for action in alert.actions]


@router.post("/actions/{action_id}/complete", response_model=PrecautionaryActionOut)
def complete(
    action_id: str,
    user: User = Depends(require_password_changed),
    db: Session = Depends(get_db),
) -> PrecautionaryActionOut:
    return to_action_out(complete_action(db, user.id, action_id))


@router.get("/risk", response_model=list[RiskAssessmentOut])
def get_risk(
    phc_id: str | None = Query(default=None),
    user: User = Depends(require_password_changed),
    db: Session = Depends(get_db),
) -> list[RiskAssessmentOut]:
    return [to_risk_out(row) for row in list_latest_risk_for_user(db, user.id, phc_id=phc_id)]


@router.get("/risk/{container_id}", response_model=RiskAssessmentOut)
def get_container_risk(
    container_id: str,
    user: User = Depends(require_password_changed),
    db: Session = Depends(get_db),
) -> RiskAssessmentOut:
    return to_risk_out(get_risk_for_container(db, user.id, container_id))
