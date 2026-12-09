"""Test setup: in-memory SQLite, seeded PHCs and users."""

import os

os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"
os.environ["SECRET_KEY"] = "test-secret-key-not-for-production"
os.environ["PASSWORD_MIN_LENGTH"] = "10"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models import PHC, Role, User, UserPHCAssignment

TEMP_PASSWORD = "TempPass#2026"
NEW_PASSWORD = "Secure#Pass2026"


@pytest.fixture()
def engine():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture()
def session_factory(engine):
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)


@pytest.fixture()
def db_session(session_factory) -> Session:
    session = session_factory()
    yield session
    session.close()


@pytest.fixture()
def seeded(db_session: Session) -> dict:
    phc_a = PHC(code="PHC-ND-01", name="Nandgaon PHC", district="Nashik", state="Maharashtra")
    phc_b = PHC(code="PHC-WR-02", name="Wardha Rural PHC", district="Wardha", state="Maharashtra")
    phc_c = PHC(code="PHC-UN-03", name="Unassigned PHC", district="Pune", state="Maharashtra")

    officer = User(
        employee_code="MO-1001",
        full_name="Meera Kulkarni",
        email="meera@example.org",
        role=Role.MEDICAL_OFFICER,
        password_hash=hash_password(TEMP_PASSWORD),
        must_change_password=True,
    )
    officer.phc_assignments = [
        UserPHCAssignment(phc=phc_a, is_primary=True),
        UserPHCAssignment(phc=phc_b),
    ]

    nurse_a = User(
        employee_code="NR-2001",
        full_name="Rajesh Pawar",
        role=Role.NURSE,
        password_hash=hash_password(TEMP_PASSWORD),
        must_change_password=False,
    )
    nurse_a.phc_assignments = [UserPHCAssignment(phc=phc_a, is_primary=True)]

    nurse_b = User(
        employee_code="NR-2002",
        full_name="Fatima Shaikh",
        role=Role.NURSE,
        password_hash=hash_password(TEMP_PASSWORD),
        must_change_password=False,
    )
    nurse_b.phc_assignments = [UserPHCAssignment(phc=phc_b, is_primary=True)]

    db_session.add_all([officer, nurse_a, nurse_b, phc_c])
    db_session.commit()

    return {
        "phc_a": phc_a.id,
        "phc_b": phc_b.id,
        "phc_c": phc_c.id,
        "officer": officer.id,
        "nurse_a": nurse_a.id,
        "nurse_b": nurse_b.id,
    }


@pytest.fixture()
def client(session_factory):
    def override_get_db():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
