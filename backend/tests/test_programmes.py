import uuid

from fastapi.testclient import TestClient

from app.core.database import engine, SessionLocal
from app.core.security import create_access_token
from app.main import app
from app.models import Base
from app.models.entities import (
    FarmerProfile,
    LocalGovernmentArea,
    User,
    UserRole,
    Ward,
)


Base.metadata.create_all(bind=engine)
client = TestClient(app)


def test_publish_and_apply_for_programme_once() -> None:
    db = SessionLocal()
    lga = LocalGovernmentArea(id=uuid.uuid4(), name=f"Programme LGA {uuid.uuid4().hex[:6]}", code=f"PROG-{uuid.uuid4().hex[:6]}", is_active=True)
    ward = Ward(id=uuid.uuid4(), lga=lga, name="Programme Ward")
    admin = User(
        id=uuid.uuid4(),
        full_name="Programme State Admin",
        phone=f"+234760{uuid.uuid4().int % 10000000:07d}",
        password_hash="unused",
        role=UserRole.STATE_ADMIN,
    )
    farmer = User(
        id=uuid.uuid4(),
        full_name="Programme Farmer",
        phone=f"+234761{uuid.uuid4().int % 10000000:07d}",
        password_hash="unused",
        role=UserRole.FARMER,
    )
    db.add_all([lga, ward, admin, farmer])
    db.flush()
    profile = FarmerProfile(
        id=uuid.uuid4(),
        user_id=farmer.id,
        farmer_number=f"JIG-P-{uuid.uuid4().hex[:8]}",
        lga_id=lga.id,
        ward_id=ward.id,
        community="Programme Community",
        farming_type="Crop",
    )
    db.add(profile)
    db.commit()
    db.close()

    created = client.post(
        "/programmes",
        headers={"Authorization": f"Bearer {create_access_token(admin.id, 'state_admin')}"},
        json={
            "title": "State improved seed programme",
            "description": "A programme for verified farmers who require improved seed support.",
            "eligibility": "Registered farmers in participating LGAs.",
            "application_instructions": "Submit your Farmer Identification Number.",
            "responsible_department": "Jigawa Agricultural Department",
            "publish": True,
        },
    )
    assert created.status_code == 201
    assert created.json()["status"] == "published"
    programme_id = created.json()["id"]

    public = client.get("/programmes/public")
    assert public.status_code == 200
    assert any(item["id"] == programme_id for item in public.json())

    headers = {"Authorization": f"Bearer {create_access_token(farmer.id, 'farmer')}"}
    first = client.post(
        f"/programmes/{programme_id}/applications",
        headers=headers,
        json={"application_data": "I am applying for improved seed support."},
    )
    assert first.status_code == 201

    duplicate = client.post(
        f"/programmes/{programme_id}/applications",
        headers=headers,
        json={"application_data": "Duplicate attempt."},
    )
    assert duplicate.status_code == 409
