import uuid

from fastapi.testclient import TestClient

from app.core.database import engine, SessionLocal
from app.core.security import create_access_token
from app.main import app
from app.models import Base
from app.models.entities import (
    ExtensionOfficer,
    FarmerProfile,
    LocalGovernmentArea,
    User,
    UserRole,
    Ward,
)


Base.metadata.create_all(bind=engine)
client = TestClient(app)


def test_officer_can_report_only_assigned_complaint() -> None:
    db = SessionLocal()
    lga = LocalGovernmentArea(id=uuid.uuid4(), name=f"Officer Test LGA {uuid.uuid4().hex[:6]}", code=f"OT-{uuid.uuid4().hex[:6]}", is_active=True)
    ward = Ward(id=uuid.uuid4(), lga=lga, name="Officer Test Ward")
    admin = User(
        id=uuid.uuid4(),
        full_name="Officer Test Admin",
        phone=f"+234740{uuid.uuid4().int % 10000000:07d}",
        password_hash="unused",
        role=UserRole.LGA_ADMIN,
        managed_lga_id=lga.id,
    )
    farmer = User(
        id=uuid.uuid4(),
        full_name="Officer Test Farmer",
        phone=f"+234741{uuid.uuid4().int % 10000000:07d}",
        password_hash="unused",
        role=UserRole.FARMER,
    )
    officer_user = User(
        id=uuid.uuid4(),
        full_name="Officer Test Officer",
        phone=f"+234742{uuid.uuid4().int % 10000000:07d}",
        password_hash="unused",
        role=UserRole.EXTENSION_OFFICER,
    )
    db.add_all([lga, ward, admin, farmer, officer_user])
    db.flush()
    farmer_profile = FarmerProfile(
        id=uuid.uuid4(),
        user_id=farmer.id,
        farmer_number=f"JIGTEST-{uuid.uuid4().hex[:8]}",
        lga_id=lga.id,
        ward_id=ward.id,
        community="Officer Community",
        farming_type="Crop",
    )
    officer = ExtensionOfficer(
        id=uuid.uuid4(),
        user_id=officer_user.id,
        employee_number=f"EX-{uuid.uuid4().hex[:8]}",
        lga_id=lga.id,
    )
    db.add_all([farmer_profile, officer])
    db.commit()

    complaint = client.post(
        "/complaints",
        headers={"Authorization": f"Bearer {create_access_token(farmer.id, 'farmer')}"},
        json={
            "title": "Officer workflow test complaint",
            "category": "Irrigation infrastructure",
            "description": "The irrigation channel has stopped supplying water to farm plots.",
            "lga_id": str(lga.id),
            "ward_id": str(ward.id),
            "community": "Officer Community",
        },
    )
    assert complaint.status_code == 201
    complaint_id = complaint.json()["id"]
    db.close()

    assigned = client.post(
        f"/officer/complaints/{complaint_id}/assign",
        headers={"Authorization": f"Bearer {create_access_token(admin.id, 'lga_admin')}"},
        json={"officer_id": str(officer.id)},
    )
    assert assigned.status_code == 200

    report = client.post(
        f"/officer/complaints/{complaint_id}/reports",
        headers={"Authorization": f"Bearer {create_access_token(officer_user.id, 'extension_officer')}"},
        json={
            "findings": "The channel outlet is blocked by sediment and vegetation.",
            "recommendations": "Clear the channel and repair the damaged outlet section.",
            "inspection_date": "2026-12-22",
            "update_status": "investigation_in_progress",
        },
    )
    assert report.status_code == 200
    assert report.json()["complaint_id"] == complaint_id
