import uuid

from fastapi.testclient import TestClient

from app.core.database import engine, SessionLocal
from app.main import app
from app.models import Base
from app.models.entities import LocalGovernmentArea, Ward


Base.metadata.create_all(bind=engine)
client = TestClient(app)


def setup_location() -> tuple[str, str]:
    db = SessionLocal()
    lga = LocalGovernmentArea(
        id=uuid.uuid4(),
        name=f"Complaint LGA {uuid.uuid4().hex[:6]}",
        code=f"CJ-{uuid.uuid4().hex[:8]}",
        is_active=True,
    )
    ward = Ward(id=uuid.uuid4(), lga=lga, name="Complaint Ward")
    db.add(lga)
    db.add(ward)
    db.commit()
    ids = (str(lga.id), str(ward.id))
    db.close()
    return ids


def test_submit_and_track_complaint() -> None:
    lga_id, ward_id = setup_location()
    phone = f"+234720{uuid.uuid4().int % 10000000:07d}"
    registered = client.post(
        "/auth/register",
        json={"full_name": "Complaint Farmer", "phone": phone, "password": "SecurePass123!"},
    )
    assert registered.status_code == 201
    login = client.post(
        "/auth/login",
        json={"phone": phone, "password": "SecurePass123!"},
    )
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    profile = client.post(
        "/farmers/me",
        headers=headers,
        json={
            "lga_id": lga_id,
            "ward_id": ward_id,
            "community": "Complaint Community",
            "farming_type": "Crop",
        },
    )
    assert profile.status_code == 201

    submitted = client.post(
        "/complaints",
        headers=headers,
        json={
            "title": "Delayed fertilizer distribution",
            "category": "Fertilizer distribution",
            "description": "Fertilizer allocation was delayed beyond the announced distribution period.",
            "lga_id": lga_id,
            "ward_id": ward_id,
            "community": "Complaint Community",
        },
    )
    assert submitted.status_code == 201
    number = submitted.json()["tracking_number"]
    assert number.startswith("JAGC-")

    tracked = client.get(f"/complaints/track/{number}")
    assert tracked.status_code == 200
    assert tracked.json()["status"] == "submitted"
