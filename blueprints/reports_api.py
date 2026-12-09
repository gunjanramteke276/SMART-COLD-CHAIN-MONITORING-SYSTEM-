"""Report preview, CSV/PDF export and the audit log endpoint."""
from datetime import datetime

from flask import Blueprint, Response, jsonify, request, session

from blueprints.auth import login_required
from database.models import AuditLog
from services.audit import log as audit_log
from services.errors import ValidationError
from services.reports import ReportService

reports_bp = Blueprint("reports_api", __name__)


def _report_args():
    return (
        (request.args.get("type") or "temperature").strip().lower(),
        (request.args.get("range") or "24h").strip().lower(),
        (request.args.get("alert_type") or "ALL").strip().upper(),
    )


@reports_bp.route("/api/reports/preview", methods=["GET"])
@login_required
def preview_report():
    report_type, range_key, alert_type = _report_args()
    report = ReportService.build(report_type, range_key=range_key, alert_type=alert_type)
    return jsonify({
        "success": True,
        "type": report_type,
        "title": report["title"],
        "subtitle": report["subtitle"],
        "headers": report["headers"],
        "rows": report["rows"][:100],
        "total": len(report["rows"]),
    })


@reports_bp.route("/api/reports/export", methods=["GET"])
@login_required
def export_report():
    report_type, range_key, alert_type = _report_args()
    file_format = (request.args.get("format") or "csv").strip().lower()
    if file_format not in ReportService.FORMATS:
        raise ValidationError("format must be 'csv' or 'pdf'.")

    report = ReportService.build(report_type, range_key=range_key, alert_type=alert_type)
    audit_log(
        action="EXPORT_REPORT",
        entity_type="Report",
        user_id=session.get("user_id"),
        details=f"Exported {report_type} report as {file_format.upper()} ({len(report['rows'])} rows).",
    )

    if file_format == "csv":
        content = ReportService.to_csv(report["headers"], report["rows"])
        mimetype = "text/csv; charset=utf-8"
    else:
        content = ReportService.to_pdf(
            report["title"], report["subtitle"], report["headers"], report["rows"]
        )
        mimetype = "application/pdf"

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"coldchain_{report_type}_{stamp}.{file_format}"
    return Response(
        content,
        mimetype=mimetype,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@reports_bp.route("/api/audit-logs", methods=["GET"])
@login_required
def audit_logs():
    query = AuditLog.query
    action = request.args.get("action")
    entity_type = request.args.get("entity_type")
    if action:
        query = query.filter(AuditLog.action == action)
    if entity_type:
        query = query.filter(AuditLog.entity_type == entity_type)
    try:
        limit = min(500, max(1, int(request.args.get("limit", 100))))
    except ValueError:
        raise ValidationError("limit must be a whole number.")

    rows = query.order_by(AuditLog.id.desc()).limit(limit).all()
    return jsonify({"success": True, "items": [row.to_dict() for row in rows]})
