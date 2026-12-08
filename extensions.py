"""
Shared Flask extension instances to prevent circular imports across blueprints and models.
"""
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate

db = SQLAlchemy()
migrate = Migrate()
