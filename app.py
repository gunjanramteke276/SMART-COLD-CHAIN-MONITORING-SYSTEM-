"""
Smart Cold Chain Monitoring System
Flask Application Factory, Extension Registration, Blueprints & Error Handlers
"""
import os
from datetime import datetime
from flask import Flask, jsonify, request, session
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from werkzeug.exceptions import HTTPException

from config import get_config
from extensions import db, migrate
from blueprints import auth_bp, views_bp, telemetry_bp, alerts_bp, resources_bp
from services.telemetry_service import TelemetryService
from services.validators import ServiceError


def create_app(config_name: str | None = None) -> Flask:
    app = Flask(__name__)
    cfg = get_config(config_name)
    app.config.from_object(cfg)

    # Initialize SQLAlchemy and Flask-Migrate
    db.init_app(app)
    migrate.init_app(app, db)

    # Import models so Alembic/Flask-Migrate detects all 14 tables
    import database.models  # noqa: F401

    # Register Blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(views_bp)
    app.register_blueprint(telemetry_bp)
    app.register_blueprint(alerts_bp)
    app.register_blueprint(resources_bp)

    # Template global context processor
    @app.context_processor
    def inject_global_data():
        bmp_enabled = True
        try:
            configs = TelemetryService.get_hardware_config_dict()
            bmp_enabled = configs.get("bmp280_enabled", "1") == "1"
        except SQLAlchemyError:
            bmp_enabled = True

        return {
            "logged_user": session.get("full_name"),
            "user_role": session.get("role"),
            "user_facility": session.get("facility"),
            "bmp280_enabled": bmp_enabled,
            "battery_enabled": False,
            "current_system_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

    # Global Error Handlers
    @app.errorhandler(ServiceError)
    def handle_service_error(err: ServiceError):
        payload = {"success": False, "error": err.message}
        if err.details is not None:
            payload["details"] = err.details
        return jsonify(payload), err.status_code

    @app.errorhandler(IntegrityError)
    def handle_integrity_error(_err: IntegrityError):
        db.session.rollback()
        return jsonify({"success": False, "error": "Database constraint violation (duplicate or invalid reference)."}), 409

    @app.errorhandler(HTTPException)
    def handle_http_exception(err: HTTPException):
        if request.path.startswith("/api/"):
            return jsonify({"success": False, "error": err.description}), err.code
        return err

    @app.errorhandler(Exception)
    def handle_unexpected_error(err: Exception):
        db.session.rollback()
        if request.path.startswith("/api/"):
            return jsonify({"success": False, "error": "Internal server error.", "details": str(err) if app.debug else None}), 500
        raise err

    # Ensure tables and baseline data exist on non-migration startup
    if os.environ.get("SKIP_AUTO_DB_INIT", "0") != "1":
        with app.app_context():
            from database.db import init_db
            init_db()

    from services.esp32_provider import ESP32TelemetryProvider
    TelemetryService.set_provider(ESP32TelemetryProvider())

    from services.mock_telemetry import start_mock_telemetry
    start_mock_telemetry(app)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=app.config.get("DEBUG", False))
