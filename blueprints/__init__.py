"""Blueprint exports registered by the app factory."""
from blueprints.alerts_api import alerts_bp
from blueprints.auth import auth_bp
from blueprints.reports_api import reports_bp
from blueprints.resources_api import resources_bp
from blueprints.telemetry_api import telemetry_bp
from blueprints.views import views_bp

__all__ = [
    "auth_bp",
    "views_bp",
    "telemetry_bp",
    "alerts_bp",
    "resources_bp",
    "reports_bp",
]
