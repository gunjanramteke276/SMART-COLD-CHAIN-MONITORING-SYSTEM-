"""Vaccine storage container routes."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import require_password_changed, require_roles
from app.api.presenters import to_container_out
from app.db.session import get_db
from app.models.container import ContainerStatus
from app.models.user import Role, User
from app.schemas.core import ContainerCreateRequest, ContainerOut, ContainerUpdateRequest
from app.services.containers import (
    create_container,
    get_container_for_user,
    list_containers_for_user,
    update_container,
)

router = APIRouter(prefix="/containers", tags=["containers"])


@router.get("", response_model=list[ContainerOut])
def get_containers(
    phc_id: str | None = Query(default=None),
    container_status: ContainerStatus | None = Query(default=None, alias="status"),
    user: User = Depends(require_password_changed),
    db: Session = Depends(get_db),
) -> list[ContainerOut]:
    items = list_containers_for_user(db, user.id, phc_id=phc_id, status=container_status)
    return [to_container_out(item) for item in items]


@router.get("/{container_id}", response_model=ContainerOut)
def get_container(
    container_id: str,
    user: User = Depends(require_password_changed),
    db: Session = Depends(get_db),
) -> ContainerOut:
    return to_container_out(get_container_for_user(db, user.id, container_id))


@router.post("", response_model=ContainerOut, status_code=status.HTTP_201_CREATED)
def add_container(
    payload: ContainerCreateRequest,
    officer: User = Depends(require_roles(Role.MEDICAL_OFFICER)),
    db: Session = Depends(get_db),
) -> ContainerOut:
    return to_container_out(create_container(db, officer.id, payload))


@router.patch("/{container_id}", response_model=ContainerOut)
def edit_container(
    container_id: str,
    payload: ContainerUpdateRequest,
    officer: User = Depends(require_roles(Role.MEDICAL_OFFICER)),
    db: Session = Depends(get_db),
) -> ContainerOut:
    return to_container_out(update_container(db, officer.id, container_id, payload))
