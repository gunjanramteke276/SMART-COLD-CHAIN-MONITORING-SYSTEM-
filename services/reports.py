"""CSV and PDF reports for telemetry, alerts and the vaccine catalog."""
import csv
import io
from datetime import datetime, timedelta

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from database.models import Alert, Telemetry, Vaccine, VaccineBatch, VaccineStorageRule
from services.errors import ValidationError
from services.simulator import backfill_history
from services.telemetry import TelemetryService

RANGES = {
    "24h": timedelta(hours=24),
    "7d": timedelta(days=7),
    "30d": timedelta(days=30),
    "all": None,
}


class ReportService:
    TYPES = {"temperature", "alerts", "vaccines"}
    FORMATS = {"csv", "pdf"}

    @staticmethod
    def build(report_type: str, range_key: str = "24h", alert_type: str = "ALL") -> dict:
        if report_type not in ReportService.TYPES:
            raise ValidationError("type must be 'temperature', 'alerts' or 'vaccines'.")
        if report_type == "temperature":
            return ReportService._temperature(range_key)
        if report_type == "alerts":
            return ReportService._alerts(alert_type)
        return ReportService._vaccines()

    # --------------------------------------------------------------- builders
    @staticmethod
    def _temperature(range_key: str) -> dict:
        if range_key not in RANGES:
            raise ValidationError("range must be '24h', '7d', '30d' or 'all'.")

        device = TelemetryService.get_default_device()
        if Telemetry.query.filter_by(device_id=device.id).count() < 5:
            backfill_history(days=30, device_id=device.id)

        window = RANGES[range_key]
        query = Telemetry.query.filter_by(device_id=device.id)
        if window is not None:
            query = query.filter(Telemetry.recorded_at >= datetime.now() - window)
        rows = query.order_by(Telemetry.recorded_at.desc()).limit(500).all()

        headers = ["Timestamp", "Device", "Temp (C)", "Humidity (%)", "Pressure (hPa)",
                   "Door", "Status", "Source"]
        data = [
            [
                row.recorded_at.strftime("%Y-%m-%d %H:%M:%S"),
                device.device_uid,
                f"{row.temperature:.2f}",
                f"{row.humidity:.1f}",
                f"{row.pressure:.1f}" if row.pressure is not None else "N/A",
                row.door_status,
                row.temp_status,
                row.data_source,
            ]
            for row in rows
        ]
        return {
            "title": "Cold Chain Temperature History",
            "subtitle": f"Device: {device.device_uid} | Range: {range_key} | Records: {len(data)}",
            "headers": headers,
            "rows": data,
        }

    @staticmethod
    def _alerts(alert_type: str = "ALL") -> dict:
        query = Alert.query
        if alert_type and alert_type != "ALL":
            query = query.filter(Alert.alert_type == alert_type)
        rows = query.order_by(Alert.triggered_at.desc()).limit(500).all()

        headers = ["ID", "Triggered At", "Type", "Severity", "Temp (C)",
                   "Acknowledged", "Resolved", "Message"]
        data = [
            [
                str(row.id),
                row.triggered_at.strftime("%Y-%m-%d %H:%M:%S"),
                row.alert_type,
                row.severity,
                f"{row.temperature_at_trigger:.2f}" if row.temperature_at_trigger is not None else "N/A",
                "Yes" if row.acknowledged else "No",
                "Yes" if row.resolved else "No",
                row.message,
            ]
            for row in rows
        ]
        label = alert_type if alert_type and alert_type != "ALL" else "All Types"
        return {
            "title": "Cold Chain Alerts and Incidents",
            "subtitle": f"Filter: {label} | Records: {len(data)}",
            "headers": headers,
            "rows": data,
        }

    @staticmethod
    def _vaccines() -> dict:
        vaccines = Vaccine.query.order_by(Vaccine.id.asc()).all()
        rules = {rule.vaccine_id: rule for rule in VaccineStorageRule.query.all()}
        batches = VaccineBatch.query.all()

        headers = ["Code", "Vaccine Name", "Manufacturer", "Storage Range (C)",
                   "Batches", "Doses Remaining"]
        data = []
        for vaccine in vaccines:
            rule = rules.get(vaccine.id)
            own_batches = [batch for batch in batches if batch.vaccine_id == vaccine.id]
            storage = (
                f"{rule.min_temp_c:.1f} to {rule.max_temp_c:.1f}" if rule else "2.0 to 8.0"
            )
            data.append([
                vaccine.code,
                vaccine.name,
                vaccine.manufacturer,
                storage,
                str(len(own_batches)),
                str(sum(batch.doses_remaining for batch in own_batches)),
            ])
        return {
            "title": "Vaccine Catalog and Stock Summary",
            "subtitle": f"Total Products: {len(data)}",
            "headers": headers,
            "rows": data,
        }

    # ---------------------------------------------------------------- exports
    @staticmethod
    def to_csv(headers, rows) -> bytes:
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(headers)
        writer.writerows(rows)
        return buffer.getvalue().encode("utf-8")

    @staticmethod
    def to_pdf(title: str, subtitle: str, headers, rows) -> bytes:
        buffer = io.BytesIO()
        document = SimpleDocTemplate(
            buffer,
            pagesize=landscape(A4),
            leftMargin=14 * mm,
            rightMargin=14 * mm,
            topMargin=14 * mm,
            bottomMargin=14 * mm,
        )
        styles = getSampleStyleSheet()
        story = [
            Paragraph(title, styles["Title"]),
            Paragraph(
                f"{subtitle} | Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                styles["Normal"],
            ),
            Spacer(1, 8),
        ]

        body_style = styles["BodyText"]
        body_style.fontSize = 8
        body_style.leading = 10

        table_rows = [headers] + (rows or [["No records"] + [""] * (len(headers) - 1)])
        formatted = [
            [Paragraph(f"<b>{cell}</b>", body_style) for cell in table_rows[0]]
        ] + [
            [
                Paragraph(
                    str(cell).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"),
                    body_style,
                )
                for cell in row
            ]
            for row in table_rows[1:]
        ]

        width = (landscape(A4)[0] - 28 * mm) / max(1, len(headers))
        table = Table(formatted, colWidths=[width] * len(headers), repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f2b46")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(table)
        document.build(story)
        return buffer.getvalue()
