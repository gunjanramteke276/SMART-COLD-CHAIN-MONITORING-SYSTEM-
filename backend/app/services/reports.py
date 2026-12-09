"""Phase 8: report building and export to CSV and PDF.

Every report is PHC-scoped. Each export writes an audit log entry.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import api_error
from app.db.base import utcnow
from app.models.alert import Alert, AlertStatus
from app.models.audit import AuditLog
from app.models.container import Container, ContainerStatus, ContainerType
from app.models.inventory import ApprovalStatus, ContainerVaccineRecord
from app.models.sensor import SensorReading
from app.services.access import assigned_phc_ids
from app.services.audit import record_audit_log

REPORT_TYPES: dict[str, dict[str, str]] = {
    "TEMPERATURE_COMPLIANCE": {
        "title": "Temperature compliance",
        "description": "Reading count, temperature range and excursions for each container.",
    },
    "INVENTORY_STOCK": {
        "title": "Inventory and expiry",
        "description": "Approved vaccine stock by container and batch, with expiry status.",
    },
    "ALERT_SUMMARY": {
        "title": "Alert summary",
        "description": "Alerts in the period, with severity, status and action progress.",
    },
    "AUDIT_TRAIL": {
        "title": "Audit trail",
        "description": "Recorded changes and exports for the assigned PHCs.",
    },
}

EXPORT_FORMATS = ("csv", "pdf")

DEFAULT_RANGE_DAYS = 30
MAX_RANGE_DAYS = 366
EXPIRY_SOON_DAYS = 30


@dataclass
class ReportData:
    key: str
    title: str
    description: str
    filters: list[str]
    summary: list[tuple[str, str]]
    columns: list[str]
    rows: list[list[str]]
    generated_at: datetime = field(default_factory=utcnow)


def _fmt_dt(value: datetime | None) -> str:
    if value is None:
        return "—"
    return value.strftime("%Y-%m-%d %H:%M")


def _fmt_date(value: date | None) -> str:
    if value is None:
        return "—"
    return value.isoformat()


def _fmt_num(value: float | None, digits: int = 1) -> str:
    if value is None:
        return "—"
    return f"{value:.{digits}f}"


def _normal_band(container_type: ContainerType) -> tuple[float, float]:
    if container_type == ContainerType.DEEP_FREEZER:
        return (-25.0, -15.0)
    return (2.0, 8.0)


def _resolve_scope(db: Session, user_id: str, phc_id: str | None) -> list[str]:
    allowed = assigned_phc_ids(db, user_id)
    if not allowed:
        return []
    if phc_id is not None:
        if phc_id not in allowed:
            raise api_error(403, "PHC_FORBIDDEN", "You are not assigned to this PHC.")
        return [phc_id]
    return allowed


def _resolve_window(date_from: date | None, date_to: date | None) -> tuple[datetime, datetime]:
    today = utcnow().date()
    end_date = date_to or today
    start_date = date_from or (end_date - timedelta(days=DEFAULT_RANGE_DAYS - 1))
    if start_date > end_date:
        raise api_error(422, "INVALID_DATE_RANGE", "The start date must not be after the end date.")
    if (end_date - start_date).days >= MAX_RANGE_DAYS:
        raise api_error(422, "DATE_RANGE_TOO_LONG", f"Use a range of {MAX_RANGE_DAYS} days or less.")
    return (
        datetime.combine(start_date, time.min),
        datetime.combine(end_date, time.max),
    )


def _filter_lines(scope: list[str], start: datetime, end: datetime) -> list[str]:
    return [
        f"Period: {start.date().isoformat()} to {end.date().isoformat()}",
        f"PHCs in scope: {len(scope)}",
        "All times are UTC.",
    ]


def _temperature_report(db: Session, scope: list[str], start: datetime, end: datetime) -> ReportData:
    containers = list(
        db.scalars(
            select(Container)
            .where(Container.phc_id.in_(scope), Container.status != ContainerStatus.DECOMMISSIONED)
            .order_by(Container.container_code)
        ).all()
    )
    readings = list(
        db.scalars(
            select(SensorReading)
            .where(
                SensorReading.phc_id.in_(scope),
                SensorReading.recorded_at >= start,
                SensorReading.recorded_at <= end,
            )
            .order_by(SensorReading.recorded_at)
        ).all()
    )

    by_container: dict[str, list[SensorReading]] = {}
    for reading in readings:
        by_container.setdefault(reading.container_id, []).append(reading)

    rows: list[list[str]] = []
    total_readings = 0
    total_excursions = 0
    for container in containers:
        items = by_container.get(container.id, [])
        low, high = _normal_band(container.container_type)
        temps = [item.temperature_c for item in items]
        excursions = sum(1 for temp in temps if temp < low or temp > high)
        total_readings += len(temps)
        total_excursions += excursions
        compliance = "—" if not temps else f"{(len(temps) - excursions) / len(temps) * 100:.1f}"
        rows.append(
            [
                container.phc.code,
                container.container_code,
                container.name,
                container.container_type.value,
                str(len(temps)),
                _fmt_num(min(temps) if temps else None),
                _fmt_num(max(temps) if temps else None),
                _fmt_num(sum(temps) / len(temps) if temps else None),
                f"{low:g} to {high:g}",
                str(excursions),
                compliance,
                str(sum(1 for item in items if item.is_simulated)),
            ]
        )

    overall = "—" if not total_readings else f"{(total_readings - total_excursions) / total_readings * 100:.1f}%"
    return ReportData(
        key="TEMPERATURE_COMPLIANCE",
        title=REPORT_TYPES["TEMPERATURE_COMPLIANCE"]["title"],
        description=REPORT_TYPES["TEMPERATURE_COMPLIANCE"]["description"],
        filters=_filter_lines(scope, start, end),
        summary=[
            ("Containers", str(len(containers))),
            ("Readings", str(total_readings)),
            ("Excursions", str(total_excursions)),
            ("Compliance", overall),
        ],
        columns=[
            "PHC",
            "Container",
            "Name",
            "Type",
            "Readings",
            "Min °C",
            "Max °C",
            "Avg °C",
            "Safe band °C",
            "Excursions",
            "Compliance %",
            "Simulated",
        ],
        rows=rows,
    )


def _inventory_report(db: Session, scope: list[str], start: datetime, end: datetime) -> ReportData:
    records = list(
        db.scalars(
            select(ContainerVaccineRecord)
            .where(
                ContainerVaccineRecord.phc_id.in_(scope),
                ContainerVaccineRecord.approval_status == ApprovalStatus.APPROVED,
            )
            .order_by(ContainerVaccineRecord.submitted_at)
        ).all()
    )

    today = utcnow().date()
    grouped: dict[tuple[str, str], dict[str, Any]] = {}
    for record in records:
        key = (record.container_id, record.batch_id)
        entry = grouped.setdefault(
            key,
            {
                "phc": record.phc.code,
                "container": record.container.container_code,
                "vaccine": record.batch.vaccine.name,
                "batch": record.batch.batch_number,
                "expiry": record.batch.expiry_date,
                "doses": 0,
            },
        )
        entry["doses"] += record.quantity_doses

    rows: list[list[str]] = []
    expired = 0
    expiring = 0
    total_doses = 0
    for entry in grouped.values():
        expiry: date = entry["expiry"]
        days_left = (expiry - today).days
        if days_left < 0:
            status = "EXPIRED"
            expired += 1
        elif days_left <= EXPIRY_SOON_DAYS:
            status = "EXPIRING_SOON"
            expiring += 1
        else:
            status = "OK"
        total_doses += entry["doses"]
        rows.append(
            [
                entry["phc"],
                entry["container"],
                entry["vaccine"],
                entry["batch"],
                _fmt_date(expiry),
                str(days_left),
                status,
                str(entry["doses"]),
            ]
        )

    return ReportData(
        key="INVENTORY_STOCK",
        title=REPORT_TYPES["INVENTORY_STOCK"]["title"],
        description=REPORT_TYPES["INVENTORY_STOCK"]["description"],
        filters=_filter_lines(scope, start, end),
        summary=[
            ("Batches", str(len(rows))),
            ("Approved doses", str(total_doses)),
            ("Expired", str(expired)),
            (f"Expiring in {EXPIRY_SOON_DAYS} days", str(expiring)),
        ],
        columns=["PHC", "Container", "Vaccine", "Batch", "Expiry", "Days left", "Status", "Doses"],
        rows=rows,
    )


def _alert_report(db: Session, scope: list[str], start: datetime, end: datetime) -> ReportData:
    alerts = list(
        db.scalars(
            select(Alert)
            .where(Alert.phc_id.in_(scope), Alert.opened_at >= start, Alert.opened_at <= end)
            .order_by(Alert.opened_at.desc())
        ).all()
    )

    rows: list[list[str]] = []
    open_count = 0
    critical_count = 0
    for alert in alerts:
        if alert.status == AlertStatus.OPEN:
            open_count += 1
        if alert.severity.value == "CRITICAL":
            critical_count += 1
        done = sum(1 for action in alert.actions if action.is_done)
        rows.append(
            [
                _fmt_dt(alert.opened_at),
                alert.phc.code,
                alert.container.container_code,
                alert.alert_type.value,
                alert.severity.value,
                alert.status.value,
                alert.acknowledged_by.full_name if alert.acknowledged_by else "—",
                f"{done}/{len(alert.actions)}",
            ]
        )

    return ReportData(
        key="ALERT_SUMMARY",
        title=REPORT_TYPES["ALERT_SUMMARY"]["title"],
        description=REPORT_TYPES["ALERT_SUMMARY"]["description"],
        filters=_filter_lines(scope, start, end),
        summary=[
            ("Alerts", str(len(alerts))),
            ("Open", str(open_count)),
            ("Critical", str(critical_count)),
            ("Acknowledged", str(len(alerts) - open_count)),
        ],
        columns=[
            "Opened (UTC)",
            "PHC",
            "Container",
            "Type",
            "Severity",
            "Status",
            "Acknowledged by",
            "Actions done",
        ],
        rows=rows,
    )


def _audit_report(db: Session, scope: list[str], start: datetime, end: datetime) -> ReportData:
    entries = list(
        db.scalars(
            select(AuditLog)
            .where(
                AuditLog.phc_id.in_(scope),
                AuditLog.created_at >= start,
                AuditLog.created_at <= end,
            )
            .order_by(AuditLog.created_at.desc())
            .limit(1000)
        ).all()
    )

    rows = [
        [
            _fmt_dt(entry.created_at),
            entry.user.full_name if entry.user else "—",
            entry.action,
            entry.entity_type,
            entry.entity_id,
            entry.reason or "—",
        ]
        for entry in entries
    ]

    return ReportData(
        key="AUDIT_TRAIL",
        title=REPORT_TYPES["AUDIT_TRAIL"]["title"],
        description=REPORT_TYPES["AUDIT_TRAIL"]["description"],
        filters=_filter_lines(scope, start, end),
        summary=[("Entries", str(len(entries))), ("Limit", "1000 newest entries")],
        columns=["Time (UTC)", "User", "Action", "Entity", "Entity ID", "Reason"],
        rows=rows,
    )


_BUILDERS = {
    "TEMPERATURE_COMPLIANCE": _temperature_report,
    "INVENTORY_STOCK": _inventory_report,
    "ALERT_SUMMARY": _alert_report,
    "AUDIT_TRAIL": _audit_report,
}


def build_report(
    db: Session,
    user_id: str,
    report_key: str,
    *,
    phc_id: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> ReportData:
    builder = _BUILDERS.get(report_key)
    if builder is None:
        raise api_error(404, "REPORT_NOT_FOUND", "Unknown report type.")

    scope = _resolve_scope(db, user_id, phc_id)
    start, end = _resolve_window(date_from, date_to)
    if not scope:
        return ReportData(
            key=report_key,
            title=REPORT_TYPES[report_key]["title"],
            description=REPORT_TYPES[report_key]["description"],
            filters=_filter_lines(scope, start, end),
            summary=[("Rows", "0")],
            columns=[],
            rows=[],
        )
    return builder(db, scope, start, end)


def render_csv(data: ReportData) -> bytes:
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow(data.columns)
    writer.writerows(data.rows)
    return buffer.getvalue().encode("utf-8")


def render_pdf(data: ReportData) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=12 * mm,
        bottomMargin=14 * mm,
        title=data.title,
        author="Smart Cold Chain Monitoring System",
    )

    styles = getSampleStyleSheet()
    cell_style = ParagraphStyle("ReportCell", parent=styles["BodyText"], fontSize=7.5, leading=9.5)
    head_style = ParagraphStyle(
        "ReportHead",
        parent=cell_style,
        fontName="Helvetica-Bold",
        textColor=colors.white,
    )

    story: list[Any] = [
        Paragraph(data.title, styles["Title"]),
        Paragraph(data.description, styles["BodyText"]),
        Spacer(1, 4),
    ]
    for line in data.filters:
        story.append(Paragraph(line, styles["BodyText"]))
    story.append(Paragraph(f"Generated: {_fmt_dt(data.generated_at)} UTC", styles["BodyText"]))
    story.append(Spacer(1, 8))

    if data.summary:
        summary_rows = [
            [Paragraph(label, head_style), Paragraph(value, cell_style)] for label, value in data.summary
        ]
        summary_table = Table(summary_rows, colWidths=[45 * mm, 45 * mm], hAlign="LEFT")
        summary_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#1e5c45")),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c9d3cc")),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        story.append(summary_table)
        story.append(Spacer(1, 10))

    if not data.columns:
        story.append(Paragraph("No data for the selected filters.", styles["BodyText"]))
    else:
        table_data: list[list[Any]] = [[Paragraph(column, head_style) for column in data.columns]]
        for row in data.rows:
            table_data.append([Paragraph(str(cell), cell_style) for cell in row])
        if len(table_data) == 1:
            table_data.append(
                [Paragraph("No data for the selected filters.", cell_style)]
                + ["" for _ in data.columns[1:]]
            )

        weights: list[float] = []
        for index, column in enumerate(data.columns):
            longest = max([len(column)] + [len(str(row[index])) for row in data.rows[:200]])
            weights.append(float(max(6, min(longest, 40))))
        total_weight = sum(weights)
        widths = [doc.width * weight / total_weight for weight in weights]

        table = Table(table_data, colWidths=widths, repeatRows=1)
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e5c45")),
                    ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#c9d3cc")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f4f7f4")]),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        story.append(table)

    def _footer(canvas, document) -> None:
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.HexColor("#5b6b60"))
        canvas.drawString(12 * mm, 8 * mm, "Smart Cold Chain Monitoring System")
        canvas.drawRightString(
            landscape(A4)[0] - 12 * mm,
            8 * mm,
            f"Page {document.page}",
        )
        canvas.restoreState()

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buffer.getvalue()


def export_report(
    db: Session,
    user_id: str,
    report_key: str,
    *,
    export_format: str,
    phc_id: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> tuple[bytes, str, str]:
    """Build a report, log the export, and return (content, filename, media type)."""
    if export_format not in EXPORT_FORMATS:
        raise api_error(422, "INVALID_FORMAT", "Use the csv or pdf format.")

    data = build_report(
        db,
        user_id,
        report_key,
        phc_id=phc_id,
        date_from=date_from,
        date_to=date_to,
    )

    start, end = _resolve_window(date_from, date_to)
    for scope_phc in _resolve_scope(db, user_id, phc_id):
        record_audit_log(
            db,
            user_id=user_id,
            phc_id=scope_phc,
            action="EXPORT_REPORT",
            entity_type="report",
            entity_id=report_key,
            new_value={
                "format": export_format,
                "date_from": start.date().isoformat(),
                "date_to": end.date().isoformat(),
                "row_count": len(data.rows),
            },
        )
    db.commit()

    if export_format == "csv":
        content = render_csv(data)
        media_type = "text/csv; charset=utf-8"
    else:
        content = render_pdf(data)
        media_type = "application/pdf"

    filename = f"coldchain-{report_key.lower()}-{data.generated_at:%Y%m%d-%H%M}.{export_format}"
    return content, filename, media_type
