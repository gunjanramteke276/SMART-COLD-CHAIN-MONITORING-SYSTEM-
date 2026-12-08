"""
Flask Blueprint package exports.
"""
from blueprints.auth import auth_bp
from blueprints.views import views_bp
from blueprints.telemetry_api import telemetry_bp
from blueprints.alerts_api import alerts_bp
from blueprints.resources_api import resources_bp

__all__ = [
    "auth_bp",
    "views_bp",
    "telemetry_bp",
    "alerts_bp",
    "resources_bp",
]
