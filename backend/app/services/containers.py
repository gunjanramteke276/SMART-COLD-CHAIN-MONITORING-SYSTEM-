"""Container management service with PHC-level isolation."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import api_error
from app.models.container import Container, ContainerStatus
from app.models.phc import PHC
from app.schemas.core import ContainerCreateRequest, ContainerUpdateRequest
from app.services.access import assigned_phc_ids, user_has_phc


def list_containers_for_user(
    db: Session,
    user_id: str,
    *,
    phc_id: str | None = None,
    status: ContainerStatus | None = None,
) -> list[Container]:
    allowed_phcs = assigned_phc_ids(db, user_id)
    if not allowed_phcs:
        return []

    if phc_id is not None:
        if phc_id not in allowed_phcs:
            raise api_error(403, "PHC_FORBIDDEN", "You are not assigned to this PHC.")
        target_phcs = [phc_id]
    else:
        target_phcs = allowed_phcs

    stmt = select(Container).where(Container.phc_id.in_(target_phcs)).order_by(Container.container_code)
    if status is not None:
        stmt = stmt.where(Container.status == status)
    return list(db.scalars(stmt).all())


def get_container_for_user(db: Session, user_id: str, container_id: str) -> Container:
    container = db.get(Container, container_id)
    if container is None:
        raise api_error(404, "CONTAINER_NOT_FOUND", "Container not found.")
    if not user_has_phc(db, user_id, container.phc_id):
        raise api_error(403, "PHC_FORBIDDEN", "You are not assigned to this PHC.")
    return container


def create_container(db: Session, user_id: str, payload: ContainerCreateRequest) -> Container:
    if not user_has_phc(db, user_id, payload.phc_id):
        raise api_error(403, "PHC_FORBIDDEN", "You are not assigned to this PHC.")

    phc = db.get(PHC, payload.phc_id)
    if phc is None or not phc.is_active:
        raise api_error(404, "PHC_NOT_FOUND", "Active PHC not found.")

    code = payload.container_code.strip().upper()
    existing = db.scalar(select(Container).where(Container.container_code == code))
    if existing is not None:
        raise api_error(409, "CONTAINER_CODE_EXISTS", f"Container code '{code}' already exists.")

    container = Container(
        phc_id=payload.phc_id,
        container_code=code,
        name=payload.name.strip(),
        container_type=payload.container_type,
        capacity_liters=payload.capacity_liters,
        status=payload.status,
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(container)
    db.commit()
    db.refresh(container)
    return container


def update_container(
    db: Session,
    user_id: str,
    container_id: str,
    payload: ContainerUpdateRequest,
) -> Container:
    container = get_container_for_user(db, user_id, container_id)

    if payload.name is not None:
        container.name = payload.name.strip()
    if payload.container_type is not None:
        container.container_type = payload.container_type
    if payload.capacity_liters is not None:
        container.capacity_liters = payload.capacity_liters
    if payload.status is not None:
        container.status = payload.status
    if payload.notes is not None:
        container.notes = payload.notes.strip() or None

    db.commit()
    db.refresh(container)
    return container
