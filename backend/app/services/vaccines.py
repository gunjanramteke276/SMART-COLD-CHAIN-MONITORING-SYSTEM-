"""Vaccine master catalogue and storage requirement service."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import api_error
from app.models.vaccine import VaccineMaster, VaccineStorageRequirement
from app.schemas.core import VaccineCreateRequest, VaccineUpdateRequest


def list_vaccines(db: Session, *, active_only: bool = False) -> list[VaccineMaster]:
    stmt = select(VaccineMaster).order_by(VaccineMaster.name)
    if active_only:
        stmt = stmt.where(VaccineMaster.is_active.is_(True))
    return list(db.scalars(stmt).all())


def get_vaccine_or_404(db: Session, vaccine_id: str) -> VaccineMaster:
    vaccine = db.get(VaccineMaster, vaccine_id)
    if vaccine is None:
        raise api_error(404, "VACCINE_NOT_FOUND", "Vaccine not found.")
    return vaccine


def create_vaccine(db: Session, payload: VaccineCreateRequest) -> VaccineMaster:
    code = payload.code.strip().upper()
    existing = db.scalar(select(VaccineMaster).where(VaccineMaster.code == code))
    if existing is not None:
        raise api_error(409, "VACCINE_CODE_EXISTS", f"Vaccine code '{code}' already exists.")

    req = payload.storage_requirement
    vaccine = VaccineMaster(
        code=code,
        name=payload.name.strip(),
        category=payload.category.strip(),
        manufacturer=payload.manufacturer.strip() if payload.manufacturer else None,
        doses_per_vial=payload.doses_per_vial,
        is_freeze_sensitive=payload.is_freeze_sensitive,
        is_heat_sensitive=payload.is_heat_sensitive,
        is_active=True,
        storage_requirement=VaccineStorageRequirement(
            min_temp_c=req.min_temp_c,
            max_temp_c=req.max_temp_c,
            ideal_temp_c=req.ideal_temp_c,
            min_humidity_pct=req.min_humidity_pct,
            max_humidity_pct=req.max_humidity_pct,
            notes=req.notes.strip() if req.notes else None,
        ),
    )
    db.add(vaccine)
    db.commit()
    db.refresh(vaccine)
    return vaccine


def update_vaccine(db: Session, vaccine_id: str, payload: VaccineUpdateRequest) -> VaccineMaster:
    vaccine = get_vaccine_or_404(db, vaccine_id)

    if payload.name is not None:
        vaccine.name = payload.name.strip()
    if payload.category is not None:
        vaccine.category = payload.category.strip()
    if payload.manufacturer is not None:
        vaccine.manufacturer = payload.manufacturer.strip() or None
    if payload.doses_per_vial is not None:
        vaccine.doses_per_vial = payload.doses_per_vial
    if payload.is_freeze_sensitive is not None:
        vaccine.is_freeze_sensitive = payload.is_freeze_sensitive
    if payload.is_heat_sensitive is not None:
        vaccine.is_heat_sensitive = payload.is_heat_sensitive
    if payload.is_active is not None:
        vaccine.is_active = payload.is_active

    if payload.storage_requirement is not None:
        req = payload.storage_requirement
        if vaccine.storage_requirement is None:
            vaccine.storage_requirement = VaccineStorageRequirement(
                min_temp_c=req.min_temp_c,
                max_temp_c=req.max_temp_c,
                ideal_temp_c=req.ideal_temp_c,
                min_humidity_pct=req.min_humidity_pct,
                max_humidity_pct=req.max_humidity_pct,
                notes=req.notes.strip() if req.notes else None,
            )
        else:
            sr = vaccine.storage_requirement
            sr.min_temp_c = req.min_temp_c
            sr.max_temp_c = req.max_temp_c
            sr.ideal_temp_c = req.ideal_temp_c
            sr.min_humidity_pct = req.min_humidity_pct
            sr.max_humidity_pct = req.max_humidity_pct
            sr.notes = req.notes.strip() if req.notes else None

    db.commit()
    db.refresh(vaccine)
    return vaccine
