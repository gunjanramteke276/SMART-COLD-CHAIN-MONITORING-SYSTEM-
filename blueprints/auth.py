"""Login, logout and the session guard used by pages and APIs."""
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

from database.models import User, now
from extensions import db
from services.audit import log as audit_log

auth_bp = Blueprint("auth", __name__)


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            if request.path.startswith("/api/"):
                return jsonify({"success": False, "error": "Authentication required."}), 401
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)

    return wrapper


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        identifier = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""

        if not identifier or not password:
            flash("Enter your username or email and password.", "warning")
            return render_template("login.html"), 400

        user = User.query.filter(
            (User.username == identifier) | (User.email == identifier.lower())
        ).first()

        if user and user.is_active and user.check_password(password):
            session.clear()
            session["user_id"] = user.id
            session["username"] = user.username
            session["full_name"] = user.full_name
            session["role"] = user.role
            session["facility"] = user.facility.name if user.facility else "Cold Chain Facility"
            user.last_login_at = now()
            audit_log(
                action="LOGIN",
                entity_type="User",
                entity_id=user.id,
                user_id=user.id,
                details=f"User {user.username} signed in.",
                commit=False,
            )
            db.session.commit()
            flash(f"Welcome back, {user.full_name}.", "success")
            return redirect(url_for("views.dashboard"))

        flash("Invalid username or password.", "danger")

    return render_template("login.html")


@auth_bp.route("/logout")
def logout():
    user_id = session.get("user_id")
    if user_id:
        audit_log(
            action="LOGOUT",
            entity_type="User",
            entity_id=user_id,
            user_id=user_id,
            details="User signed out.",
        )
    session.clear()
    flash("You have been signed out.", "info")
    return redirect(url_for("auth.login"))
