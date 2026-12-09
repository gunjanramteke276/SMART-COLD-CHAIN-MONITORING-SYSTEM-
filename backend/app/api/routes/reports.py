"""Report and export routes (Medical Officer only, PHC-scoped)."""

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models.user import Role, User
from app.schemas.core import ReportPreviewOut, ReportSummaryItem, ReportTypeOut
from app.services.reports import REPORT_TYPES, build_report, export_report

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("", response_model=list[ReportTypeOut])
def get_report_types(
    _: User = Depends(require_roles(Role.MEDICAL_OFFICER)),
) -> list[ReportTypeOut]:
    return [
        ReportTypeOut(key=key, title=meta["title"], description=meta["description"])
        for key, meta in REPORT_TYPES.items()
    ]


@router.get("/{report_key}", response_model=ReportPreviewOut)
def preview_report(
    report_key: str,
    phc_id: str | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    officer: User = Depends(require_roles(Role.MEDICAL_OFFICER)),
    db: Session = Depends(get_db),
) -> ReportPreviewOut:
    data = build_report(
        db,
        officer.id,
        report_key,
        phc_id=phc_id,
        date_from=date_from,
        date_to=date_to,
    )
    return ReportPreviewOut(
        key=data.key,
        title=data.title,
        description=data.description,
        generated_at=data.generated_at,
        filters=data.filters,
        summary=[ReportSummaryItem(label=label, value=value) for label, value in data.summary],
        columns=data.columns,
        rows=data.rows,
        row_count=len(data.rows),
    )


@router.get("/{report_key}/export")
def download_report(
    report_key: str,
    export_format: Literal["csv", "pdf"] = Query(default="csv", alias="format"),
    phc_id: str | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    officer: User = Depends(require_roles(Role.MEDICAL_OFFICER)),
    db: Session = Depends(get_db),
) -> Response:
    content, filename, media_type = export_report(
        db,
        officer.id,
        report_key,
        export_format=export_format,
        phc_id=phc_id,
        date_from=date_from,
        date_to=date_to,
    )
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
