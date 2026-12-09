"""
Smart Cold Chain Monitoring System - application factory.

Run locally with:  python app.py
"""
import os

from flask import Flask, jsonify, render_template, request, session
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from werkzeug.exceptions import HTTPException

from blueprints import (
    alerts_bp,
    auth_bp,
    reports_bp,
    resources_bp,
    telemetry_bp,
    views_bp,
)
from config import get_config
from extensions import db
from services.errors import ServiceError


def create_app(config_name: str | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(get_config(config_name))

    db.init_app(app)
    import database.models  # noqa: F401  (register models before create_all)

    app.register_blueprint(auth_bp)
    app.register_blueprint(views_bp)
    app.register_blueprint(telemetry_bp)
    app.register_blueprint(alerts_bp)
    app.register_blueprint(resources_bp)
    app.register_blueprint(reports_bp)

    @app.context_processor
    def inject_globals():
        return {
            "logged_user": session.get("full_name"),
            "user_role": session.get("role"),
            "user_facility": session.get("facility"),
        }

    @app.after_request
    def security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        return response

    # ------------------------------------------------------------------ errors
    @app.errorhandler(ServiceError)
    def handle_service_error(error: ServiceError):
        payload = {"success": False, "error": error.message}
        if error.details is not None:
            payload["details"] = error.details
        return jsonify(payload), error.status_code

    @app.errorhandler(IntegrityError)
    def handle_integrity_error(_error: IntegrityError):
        db.session.rollback()
        return jsonify({
            "success": False,
            "error": "Duplicate or invalid reference. This record already exists.",
        }), 409

    @app.errorhandler(SQLAlchemyError)
    def handle_database_error(_error: SQLAlchemyError):
        db.session.rollback()
        app.logger.exception("Database error")
        return jsonify({"success": False, "error": "Database error."}), 500

    @app.errorhandler(HTTPException)
    def handle_http_error(error: HTTPException):
        if request.path.startswith("/api/"):
            return jsonify({"success": False, "error": error.description}), error.code
        if error.code == 404:
            return render_template("404.html"), 404
        return error

    @app.errorhandler(Exception)
    def handle_unexpected_error(error: Exception):
        db.session.rollback()
        app.logger.exception("Unhandled error")
        if request.path.startswith("/api/"):
            return jsonify({"success": False, "error": "Internal server error."}), 500
        raise error

    # ------------------------------------------------------------ startup work
    if os.environ.get("SKIP_AUTO_DB_INIT", "0") != "1":
        with app.app_context():
            from database import init_db

            init_db()

    from services.simulator import start_poller

    start_poller(app)
    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=app.config.get("DEBUG", False))
