"""
Database connection helper and SQLAlchemy lifecycle utilities.
"""
import os
import sqlite3
from extensions import db

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_FILE = os.path.join(BASE_DIR, "..", "coldchain.db")


def get_db_connection():
    """Legacy SQLite connection helper retained for migration scripts."""
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create SQLAlchemy tables if needed and seed baseline data."""
    from database.seed import seed_default_data

    db.create_all()
    seed_default_data()
