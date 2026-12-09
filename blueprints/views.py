"""Page routes. Each URL renders one template in templates/."""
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
    return render_template("dashboard.html")


@views_bp.route("/sensors")
@login_required
def sensors():
    return render_template("sensors.html")


@views_bp.route("/alerts")
@login_required
def alerts():
    return render_template("alerts.html")


@views_bp.route("/device-status")
@login_required
def device_status():
    return render_template("device_status.html")


@views_bp.route("/vaccines")
@login_required
def vaccines():
    return render_template("vaccines.html")


@views_bp.route("/refrigerators")
@login_required
def refrigerators():
    return render_template("refrigerators.html")


@views_bp.route("/reports")
@login_required
def reports():
    return render_template("reports.html")
