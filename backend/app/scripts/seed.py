"""Create the demo PHCs, users, vaccine catalogue, containers, and initial inventory. Safe to run more than once.

Usage (from the backend folder):
    python -m app.scripts.seed
"""

from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.base import Base, utcnow
from app.db.session import SessionLocal, engine
from app.models.container import Container, ContainerStatus, ContainerType
from app.models.inventory import ApprovalStatus, ContainerVaccineRecord, VaccineBatch
from app.models.phc import PHC
from app.models.sensor import SensorDevice, SensorReading, SensorSourceType
from app.models.user import Role, User, UserPHCAssignment
from app.models.vaccine import VaccineMaster, VaccineStorageRequirement
from app.services.sensors import generate_simulated_readings

DEMO_PASSWORD = "Coldchain#2026"

PHCS = [
    {
        "code": "PHC-ND-01",
        "name": "Nandgaon Primary Health Centre",
        "district": "Nashik",
        "state": "Maharashtra",
        "address": "Station Road, Nandgaon, Nashik",
        "contact_phone": "+91-2552-242100",
    },
    {
        "code": "PHC-WR-02",
        "name": "Wardha Rural Primary Health Centre",
        "district": "Wardha",
        "state": "Maharashtra",
        "address": "Civil Lines, Wardha",
        "contact_phone": "+91-7152-240200",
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

VACCINES = [
    {
        "code": "VAC-BCG",
        "name": "BCG Vaccine",
        "category": "Live Attenuated",
        "manufacturer": "Serum Institute of India",
        "doses_per_vial": 10,
        "is_freeze_sensitive": False,
        "is_heat_sensitive": True,
        "min_temp_c": 2.0,
        "max_temp_c": 8.0,
        "ideal_temp_c": 5.0,
        "min_humidity_pct": 30.0,
        "max_humidity_pct": 65.0,
        "notes": "Store in ILR at +2C to +8C; protect from direct light.",
    },
    {
        "code": "VAC-OPV",
        "name": "Oral Polio Vaccine (bOPV)",
        "category": "Live Attenuated",
        "manufacturer": "Bharat Biotech",
        "doses_per_vial": 20,
        "is_freeze_sensitive": False,
        "is_heat_sensitive": True,
        "min_temp_c": -25.0,
        "max_temp_c": -15.0,
        "ideal_temp_c": -20.0,
        "min_humidity_pct": 25.0,
        "max_humidity_pct": 60.0,
        "notes": "Long-term storage in Deep Freezer (-15C to -25C); +2C to +8C at PHC ILR for short term.",
    },
    {
        "code": "VAC-PENTA",
        "name": "Pentavalent (DTwP-HepB-Hib)",
        "category": "Inactivated / Freeze-Sensitive",
        "manufacturer": "Serum Institute of India",
        "doses_per_vial": 10,
        "is_freeze_sensitive": True,
        "is_heat_sensitive": True,
        "min_temp_c": 2.0,
        "max_temp_c": 8.0,
        "ideal_temp_c": 5.0,
        "min_humidity_pct": 30.0,
        "max_humidity_pct": 65.0,
        "notes": "Never freeze. Perform shake test if freeze exposure is suspected.",
    },
    {
        "code": "VAC-MR",
        "name": "Measles-Rubella (MR)",
        "category": "Live Attenuated",
        "manufacturer": "Serum Institute of India",
        "doses_per_vial": 5,
        "is_freeze_sensitive": False,
        "is_heat_sensitive": True,
        "min_temp_c": 2.0,
        "max_temp_c": 8.0,
        "ideal_temp_c": 4.5,
        "min_humidity_pct": 30.0,
        "max_humidity_pct": 65.0,
        "notes": "Store at +2C to +8C; use reconstituted vials within 4 hours.",
    },
]

CONTAINERS = [
    {
        "phc_code": "PHC-ND-01",
        "container_code": "ILR-ND-01",
        "name": "Ice-Lined Refrigerator #1",
        "container_type": ContainerType.ILR,
        "capacity_liters": 120.0,
        "status": ContainerStatus.ACTIVE,
        "notes": "Primary +2C to +8C vaccine storage unit.",
    },
    {
        "phc_code": "PHC-ND-01",
        "container_code": "DF-ND-01",
        "name": "Deep Freezer #1",
        "container_type": ContainerType.DEEP_FREEZER,
        "capacity_liters": 90.0,
        "status": ContainerStatus.ACTIVE,
        "notes": "Ice-pack conditioning and OPV storage.",
    },
    {
        "phc_code": "PHC-WR-02",
        "container_code": "ILR-WR-01",
        "name": "Ice-Lined Refrigerator #1",
        "container_type": ContainerType.ILR,
        "capacity_liters": 120.0,
        "status": ContainerStatus.ACTIVE,
        "notes": "Primary +2C to +8C vaccine storage unit.",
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

    user_by_code: dict[str, User] = {}
    for item in USERS:
        existing = db.scalars(select(User).where(User.employee_code == item["employee_code"])).first()
        if existing is not None:
            user_by_code[item["employee_code"]] = existing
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
        db.flush()
        user_by_code[item["employee_code"]] = user
        print(f"created user {item['employee_code']} ({item['role'].value})")

    vaccine_by_code: dict[str, VaccineMaster] = {}
    for item in VACCINES:
        vac = db.scalars(select(VaccineMaster).where(VaccineMaster.code == item["code"])).first()
        if vac is None:
            vac = VaccineMaster(
                code=item["code"],
                name=item["name"],
                category=item["category"],
                manufacturer=item["manufacturer"],
                doses_per_vial=item["doses_per_vial"],
                is_freeze_sensitive=item["is_freeze_sensitive"],
                is_heat_sensitive=item["is_heat_sensitive"],
                is_active=True,
                storage_requirement=VaccineStorageRequirement(
                    min_temp_c=item["min_temp_c"],
                    max_temp_c=item["max_temp_c"],
                    ideal_temp_c=item["ideal_temp_c"],
                    min_humidity_pct=item["min_humidity_pct"],
                    max_humidity_pct=item["max_humidity_pct"],
                    notes=item["notes"],
                ),
            )
            db.add(vac)
            db.flush()
            print(f"created vaccine {vac.code}")
        vaccine_by_code[item["code"]] = vac

    container_by_code: dict[str, Container] = {}
    for item in CONTAINERS:
        cont = db.scalars(select(Container).where(Container.container_code == item["container_code"])).first()
        if cont is None:
            cont = Container(
                phc_id=phc_by_code[item["phc_code"]].id,
                container_code=item["container_code"],
                name=item["name"],
                container_type=item["container_type"],
                capacity_liters=item["capacity_liters"],
                status=item["status"],
                notes=item["notes"],
            )
            db.add(cont)
            db.flush()
            print(f"created container {cont.container_code}")
        container_by_code[item["container_code"]] = cont

    # Seed initial approved inventory if none exists yet.
    if db.scalars(select(ContainerVaccineRecord)).first() is None:
        today = date.today()
        officer = user_by_code["MO-1001"]
        batch_penta = VaccineBatch(
            vaccine_id=vaccine_by_code["VAC-PENTA"].id,
            batch_number="PNT-2026-01",
            manufacturing_date=today - timedelta(days=90),
            expiry_date=today + timedelta(days=365),
            doses_received=400,
            received_date=today - timedelta(days=10),
        )
        batch_bcg = VaccineBatch(
            vaccine_id=vaccine_by_code["VAC-BCG"].id,
            batch_number="BCG-2026-04",
            manufacturing_date=today - timedelta(days=60),
            expiry_date=today + timedelta(days=300),
            doses_received=250,
            received_date=today - timedelta(days=5),
        )
        db.add_all([batch_penta, batch_bcg])
        db.flush()

        now = utcnow()
        db.add_all(
            [
                ContainerVaccineRecord(
                    phc_id=phc_by_code["PHC-ND-01"].id,
                    container_id=container_by_code["ILR-ND-01"].id,
                    batch_id=batch_penta.id,
                    quantity_doses=400,
                    approval_status=ApprovalStatus.APPROVED,
                    submitted_by_id=user_by_code["NR-2001"].id,
                    reviewed_by_id=officer.id,
                    submitted_at=now,
                    reviewed_at=now,
                    notes="Initial approved stock.",
                ),
                ContainerVaccineRecord(
                    phc_id=phc_by_code["PHC-WR-02"].id,
                    container_id=container_by_code["ILR-WR-01"].id,
                    batch_id=batch_bcg.id,
                    quantity_doses=250,
                    approval_status=ApprovalStatus.APPROVED,
                    submitted_by_id=user_by_code["NR-2002"].id,
                    reviewed_by_id=officer.id,
                    submitted_at=now,
                    reviewed_at=now,
                    notes="Initial approved stock.",
                ),
            ]
        )
        print("created initial vaccine batches and inventory records")

    # Seed simulated sensor devices and 24h of readings for each container.
    for cont_code, cont in container_by_code.items():
        dev = db.scalars(select(SensorDevice).where(SensorDevice.container_id == cont.id)).first()
        if dev is None:
            dev = SensorDevice(
                phc_id=cont.phc_id,
                container_id=cont.id,
                device_code=f"SIM-{cont_code}",
                source_type=SensorSourceType.SIMULATED,
                is_online=True,
                last_seen_at=utcnow(),
            )
            db.add(dev)
            db.flush()
            print(f"created simulated sensor {dev.device_code}")

    if db.scalars(select(SensorReading)).first() is None:
        officer = user_by_code["MO-1001"]
        db.commit()
        generated = generate_simulated_readings(db, officer.id, points_per_device=24, step_minutes=60)
        print(f"generated {len(generated)} simulated sensor readings")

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
