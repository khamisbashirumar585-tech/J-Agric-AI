import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.database import engine, SessionLocal
from app.main import app
from app.models import Base
from app.models.entities import LocalGovernmentArea, Ward


Base.metadata.create_all(bind=engine)
client = TestClient(app)


def create_lga_and_ward() -> tuple[str, str]:
    db = SessionLocal()
    lga_id = uuid.uuid4()
    ward_id = uuid.uuid4()
    lga = db.scalar(select(LocalGovernmentArea).where(LocalGovernmentArea.code == "JG-TEST"))
    if lga is None:
        lga = LocalGovernmentArea(id=lga_id, name=f"Test LGA {uuid.uuid4().hex[:6]}", code=f"JG-{uuid.uuid4().hex[:6]}", is_active=True)
        db.add(lga)
        db.flush()
        ward = Ward(id=ward_id, lga_id=lga.id, name="Test Ward")
        db.add(ward)
    else:
        ward = db.scalar(select(Ward).where(Ward.lga_id == lga.id))
        if ward is None:
            ward = Ward(id=ward_id, lga_id=lga.id, name="Test Ward")
            db.add(ward)
    db.commit()
    db.refresh(lga)
    db.refresh(ward)
    ids = (str(lga.id), str(ward.id))
    db.close()
    return ids


def register_and_login(phone: str) -> str:
    registered = client.post(
        "/auth/register",
        json={"full_name": "Stage Five Farmer", "phone": phone, "password": "SecurePass123!"},
    )
    assert registered.status_code in (201, 409)
    login = client.post(
        "/auth/login",
        json={"phone": phone, "password": "SecurePass123!"},
    )
    assert login.status_code == 200
    return login.json()["access_token"]


def test_create_read_update_farmer_profile() -> None:
    lga_id, ward_id = create_lga_and_ward()
    phone = f"+234700{uuid.uuid4().int % 10000000:07d}"
    token = register_and_login(phone)
    headers = {"Authorization": f"Bearer {token}"}
    payload = {
        "gender": "female",
        "lga_id": lga_id,
        "ward_id": ward_id,
        "community": "Test Community",
        "farm_location": "Test Farm",
        "farming_type": "Crop",
        "farm_size": "2 hectares",
        "primary_crops": "millet, maize",
    }

    created = client.post("/farmers/me", headers=headers, json=payload)
    assert created.status_code == 201
    assert created.json()["farmer_number"].startswith("JIG-")

    read = client.get("/farmers/me", headers=headers)
    assert read.status_code == 200
    assert read.json()["community"] == "Test Community"

    payload["community"] = "Updated Community"
    updated = client.put("/farmers/me", headers=headers, json=payload)
    assert updated.status_code == 200
    assert updated.json()["community"] == "Updated Community"
