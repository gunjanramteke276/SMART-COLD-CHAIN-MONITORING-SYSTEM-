"""
Reports & Export Service for Temperature History, Alerts, and Vaccine List.
Generates downloadable CSV and PDF reports from live database records.
"""
import csv
import io
from datetime import datetime, timedelta

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from database.models import Alert, Vaccine, VaccineBatch, VaccineStorageRule
from services.telemetry_service import TelemetryService
from services.validators import ValidationError


class ReportService:
    VALID_TYPES = {"temperature", "alerts", "vaccines"}
    VALID_FORMATS = {"csv", "pdf"}

    @staticmethod
    def build_report_data(
        report_type: str,
        range_key: str = "24h",
        alert_type: str | None = None,
    ) -> dict:
        if report_type not in ReportService.VALID_TYPES:
            raise ValidationError("Invalid report type. Must be 'temperature', 'alerts', or 'vaccines'.")

        if report_type == "temperature":
            return ReportService._temperature_report(range_key)
        if report_type == "alerts":
            return ReportService._alerts_report(alert_type)
        return ReportService._vaccines_report()

    @staticmethod
    def _temperature_report(range_key: str = "24h") -> dict:
        range_map = {
            "24h": timedelta(hours=24),
            "7d": timedelta(days=7),
            "30d": timedelta(days=30),
            "all": None,
        }
        if range_key not in range_map:
            raise ValidationError("Invalid range. Must be '24h', '7d', '30d', or 'all'.")

        device = TelemetryService.get_default_device()
        latest = TelemetryService.get_latest_reading(device_id=device.id)
        if not latest or latest.data_source != "ESP32_HARDWARE":
            from services.mock_telemetry import MockTelemetryService
            MockTelemetryService.backfill_historical_data(days=30, device_id=device.id)

        delta = range_map[range_key]
        cutoff = (datetime.now() - delta) if delta is not None else None
        records = TelemetryService.get_telemetry_range(
            device_id=device.id, cutoff=cutoff, descending=True, limit=500
        )
        headers = ["Timestamp", "Device", "Temp (C)", "Humidity (%)", "Pressure (hPa)", "Door", "Status", "Source"]
        rows = [
            [
                r.recorded_at.strftime("%Y-%m-%d %H:%M:%S") if r.recorded_at else "",
                device.device_uid,
                f"{r.temperature:.2f}",
                f"{r.humidity:.1f}",
                f"{r.pressure:.1f}" if r.pressure is not None else "N/A",
                r.door_status,
                r.temp_status,
                r.data_source,
            ]
            for r in records
        ]
        return {
            "title": "Cold Chain Temperature History Report",
            "subtitle": f"Device: {device.device_uid} | Range: {range_key} | Records: {len(rows)}",
            "headers": headers,
            "rows": rows,
        }

    @staticmethod
    def _alerts_report(alert_type: str | None = None) -> dict:
        query = Alert.query
        if alert_type and alert_type != "ALL":
            query = query.filter(Alert.alert_type == alert_type)

        records = query.order_by(Alert.triggered_at.desc(), Alert.id.desc()).limit(500).all()
        headers = ["ID", "Triggered At", "Type", "Severity", "Temp (C)", "Acknowledged", "Resolved", "Message"]
        rows = [
            [
                str(a.id),
                a.triggered_at.strftime("%Y-%m-%d %H:%M:%S") if a.triggered_at else "",
                a.alert_type,
                a.severity,
                f"{a.temperature_at_trigger:.2f}" if a.temperature_at_trigger is not None else "N/A",
                "Yes" if a.acknowledged else "No",
                "Yes" if a.resolved else "No",
                a.message,
            ]
            for a in records
        ]
        filter_label = alert_type if alert_type and alert_type != "ALL" else "All Types"
        return {
            "title": "Cold Chain Alerts & Incidents Report",
            "subtitle": f"Filter: {filter_label} | Records: {len(rows)}",
            "headers": headers,
            "rows": rows,
        }

    @staticmethod
    def _vaccines_report() -> dict:
        vaccines = Vaccine.query.order_by(Vaccine.id.asc()).all()
        rules_by_vac = {r.vaccine_id: r for r in VaccineStorageRule.query.all()}
        batches = VaccineBatch.query.all()

        headers = [
            "Code",
            "Vaccine Name",
            "Manufacturer",
            "Antigen Type",
            "Heat Sensitivity",
            "Storage Range (C)",
            "Batches",
            "Doses Remaining",
        ]
        rows = []
        for v in vaccines:
            rule = rules_by_vac.get(v.id)
            vac_batches = [b for b in batches if b.vaccine_id == v.id]
            doses_total = sum(b.doses_remaining for b in vac_batches)
            storage_range = f"{rule.min_temp_c:.1f} to {rule.max_temp_c:.1f}" if rule else "2.0 to 8.0"
            rows.append([
                v.code,
                v.name,
                v.manufacturer,
                v.antigen_type or "N/A",
                v.heat_sensitivity,
                storage_range,
                str(len(vac_batches)),
                str(doses_total),
            ])

        return {
            "title": "Vaccine Catalog & Stock Summary Report",
            "subtitle": f"Total Vaccine Products: {len(rows)}",
            "headers": headers,
            "rows": rows,
        }

    @staticmethod
    def to_csv_bytes(headers: list[str], rows: list[list[str]]) -> bytes:
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(headers)
        writer.writerows(rows)
        return buf.getvalue().encode("utf-8")

    @staticmethod
    def to_pdf_bytes(title: str, subtitle: str, headers: list[str], rows: list[list[str]]) -> bytes:
        buf = io.BytesIO()
        doc = SimpleDocTemplate(
            buf,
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

        table_data = [headers] + (rows if rows else [["No records available"] + [""] * (len(headers) - 1)])
        # Wrap long cell text cleanly with Paragraphs
        cell_style = styles["BodyText"]
        cell_style.fontSize = 8
        cell_style.leading = 10
        header_style = styles["BodyText"]
        header_style.fontSize = 8.5
        header_style.leading = 10
        header_style.textColor = colors.white

        formatted_data = [
            [Paragraph(f"<b>{h}</b>", header_style) for h in table_data[0]]
        ] + [
            [Paragraph(str(cell).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"), cell_style) for cell in row]
            for row in table_data[1:]
        ]

        avail_width = landscape(A4)[0] - 28 * mm
        col_width = avail_width / max(1, len(headers))
        table = Table(formatted_data, colWidths=[col_width] * len(headers), repeatRows=1)
        table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f2b46")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ])
        )
        story.append(table)
        doc.build(story)
        return buf.getvalue()
