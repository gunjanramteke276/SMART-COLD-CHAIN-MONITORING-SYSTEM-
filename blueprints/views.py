"""
Web Page Views Blueprint (Preserves all 5 core Cold Chain UI routes).
"""
from flask import Blueprint, redirect, render_template, session, url_for
from blueprints.auth import login_required

views_bp = Blueprint("views", __name__)


@views_bp.route("/")
def home():
    if "user_id" in session:
        return redirect(url_for("views.dashboard"))
    return redirect(url_for("auth.login"))


@views_bp.route("/dashboard")
@login_required
def dashboard():
    """Main Dashboard: Temp, Humidity, Optional Pressure, Door, RTC Date/Time, LCD, Active Alerts, Simple History."""
    return render_template("dashboard.html")


@views_bp.route("/sensors")
@login_required
def sensors():
    """Sensor Monitoring Page: DS18B20, AHT20, BMP280, DS3231, Door, Battery (disabled)."""
    return render_template("sensors.html")


@views_bp.route("/alerts")
@login_required
def alerts():
    """Alerts Page: Temperature breaches (>8°C, <2°C), Door open alerts, Buzzer activity."""
    return render_template("alerts.html")


@views_bp.route("/device-status")
@login_required
def device_status():
    """Device Status Page: ESP32 hardware connection status, pin configurations, LCD preview, sensor health."""
    return render_template("device_status.html")


@views_bp.route("/vaccines")
@login_required
def vaccines():
    """Vaccine catalog, storage requirements, and batch inventory management."""
    return render_template("vaccines.html")


@views_bp.route("/refrigerators")
@login_required
def refrigerators():
    """Refrigerator management: units, storage limits, assignments, and telemetry details."""
    return render_template("refrigerators.html")


@views_bp.route("/reports")
@login_required
def reports():
    """Reports & Export Center for telemetry, alerts, and vaccine stock."""
    return render_template("reports.html")
