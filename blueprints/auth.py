"""
Authentication Blueprint and RBAC decorators.
"""
from functools import wraps
from flask import (
    Blueprint,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from extensions import db
from database.models import User, current_ts
from services.audit_service import AuditService

auth_bp = Blueprint("auth", __name__)


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            if request.path.startswith("/api/"):
                return jsonify({"success": False, "error": "Authentication required."}), 401
            return redirect(url_for("auth.login"))
        return f(*args, **kwargs)

    return decorated


def roles_required(*allowed_roles):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if "user_id" not in session:
                if request.path.startswith("/api/"):
                    return jsonify({"success": False, "error": "Authentication required."}), 401
                return redirect(url_for("auth.login"))
            if session.get("role") not in allowed_roles:
                if request.path.startswith("/api/"):
                    return jsonify({"success": False, "error": "Insufficient role permissions."}), 403
                flash("Access restricted for your role.", "warning")
                return redirect(url_for("views.dashboard"))
            return f(*args, **kwargs)

        return decorated

    return decorator


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        identifier = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()

        if not identifier or not password:
            flash("Username/email and password are required.", "warning")
            return render_template("login.html"), 400

        user = User.query.filter(
            (User.username == identifier) | (User.email == identifier.lower())
        ).first()

        if user and user.is_active and user.check_password(password):
            session["user_id"] = user.id
            session["username"] = user.username
            session["full_name"] = user.full_name
            session["role"] = user.role
            session["facility"] = (
                user.facility_ref.name if user.facility_ref else user.facility_name
            )
            user.last_login_at = current_ts()
            AuditService.log(
                action="LOGIN",
                entity_type="User",
                entity_id=user.id,
                user_id=user.id,
                details=f"User {user.username} signed in.",
                commit=False,
            )
            db.session.commit()
            flash(f"Welcome back, {user.full_name}!", "success")
            return redirect(url_for("views.dashboard"))

        flash("Invalid operator credentials. Please check your username and password.", "danger")

    return render_template("login.html")


@auth_bp.route("/logout")
def logout():
    uid = session.get("user_id")
    if uid:
        AuditService.log(
            action="LOGOUT",
            entity_type="User",
            entity_id=uid,
            user_id=uid,
            details=f"User {session.get('username')} signed out.",
        )
    session.clear()
    flash("You have been signed out successfully.", "info")
    return redirect(url_for("auth.login"))
