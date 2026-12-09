"""Create the demo PHCs and users. Safe to run more than once.

Usage (from the backend folder):
    python -m app.scripts.seed
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models.phc import PHC
from app.models.user import Role, User, UserPHCAssignment

DEMO_PASSWORD = "Coldchain#2026"

PHCS = [
    {
        "code": "PHC-ND-01",
        "name": "Nandgaon Primary Health Centre",
        "district": "Nashik",
        "state": "Maharashtra",
    },
    {
        "code": "PHC-WR-02",
        "name": "Wardha Rural Primary Health Centre",
        "district": "Wardha",
        "state": "Maharashtra",
    },
]

USERS = [
    {
        "employee_code": "MO-1001",
        "full_name": "Dr. Meera Kulkarni",
        "email": "meera.kulkarni@example.org",
        "role": Role.MEDICAL_OFFICER,
        "phc_codes": ["PHC-ND-01", "PHC-WR-02"],
    },
    {
        "employee_code": "NR-2001",
        "full_name": "Rajesh Pawar",
        "email": "rajesh.pawar@example.org",
        "role": Role.NURSE,
        "phc_codes": ["PHC-ND-01"],
    },
    {
        "employee_code": "NR-2002",
        "full_name": "Fatima Shaikh",
        "email": "fatima.shaikh@example.org",
        "role": Role.NURSE,
        "phc_codes": ["PHC-WR-02"],
    },
]


def seed(db: Session) -> None:
    phc_by_code: dict[str, PHC] = {}
    for item in PHCS:
        phc = db.scalars(select(PHC).where(PHC.code == item["code"])).first()
        if phc is None:
            phc = PHC(**item)
            db.add(phc)
            db.flush()
            print(f"created PHC {phc.code}")
        phc_by_code[item["code"]] = phc

    for item in USERS:
        existing = db.scalars(select(User).where(User.employee_code == item["employee_code"])).first()
        if existing is not None:
            print(f"kept user {item['employee_code']}")
            continue
        user = User(
            employee_code=item["employee_code"],
            full_name=item["full_name"],
            email=item["email"],
            role=item["role"],
            password_hash=hash_password(DEMO_PASSWORD),
            is_active=True,
            must_change_password=True,
        )
        user.phc_assignments = [
            UserPHCAssignment(phc=phc_by_code[code], is_primary=index == 0)
            for index, code in enumerate(item["phc_codes"])
        ]
        db.add(user)
        print(f"created user {item['employee_code']} ({item['role'].value})")

    db.commit()


def main() -> None:
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed(db)

    print("")
    print("Demo accounts (all must change the password on first sign-in):")
    for item in USERS:
        print(f"  {item['employee_code']:<8} {DEMO_PASSWORD}  {item['role'].value}")


if __name__ == "__main__":
    main()
