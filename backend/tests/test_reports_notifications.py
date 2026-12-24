import uuid

from fastapi.testclient import TestClient

from app.core.database import engine, SessionLocal
from app.core.security import create_access_token
from app.main import app
from tests.helpers import make_farmer_profile
from app.models import Base
from app.models.entities import Complaint, ComplaintStatus, LocalGovernmentArea, Notification, User, UserRole


Base.metadata.create_all(bind=engine)
client = TestClient(app)


def test_notification_read_state_csv_and_metrics() -> None:
    db = SessionLocal()
    lga = LocalGovernmentArea(id=uuid.uuid4(), name=f"Report LGA {uuid.uuid4().hex[:6]}", code=f"REP-{uuid.uuid4().hex[:6]}", is_active=True)
    admin = User(
        id=uuid.uuid4(),
        full_name="Report Admin",
        phone=f"+234770{uuid.uuid4().int % 10000000:07d}",
        password_hash="unused",
        role=UserRole.STATE_ADMIN,
    )
    db.add_all([lga, admin])
    db.flush()
    farmer = make_farmer_profile(db, lga)
    complaint = Complaint(
        id=uuid.uuid4(),
        tracking_number=f"R-{uuid.uuid4().hex[:8]}",
        farmer_profile_id=farmer.id,
        title="Report complaint",
        category="Irrigation",
        description="Complaint data used for report verification.",
        lga_id=lga.id,
        status=ComplaintStatus.RESOLVED,
    )
    notification = Notification(
        id=uuid.uuid4(),
        user_id=admin.id,
        title="Report notification",
        message="A report is available.",
        type="report",
    )
    db.add_all([complaint, notification])
    db.commit()
    db.close()
    token = create_access_token(admin.id, "state_admin")
    headers = {"Authorization": f"Bearer {token}"}

    notifications = client.get("/notifications", headers=headers)
    assert notifications.status_code == 200
    assert notifications.json()[0]["title"] == "Report notification"

    marked = client.patch(f"/notifications/{notification.id}/read", headers=headers)
    assert marked.status_code == 200
    assert marked.json()["read_at"] is not None

    csv_result = client.get("/reports/complaints.csv", headers=headers)
    assert csv_result.status_code == 200
    assert "tracking_number" in csv_result.text
    assert complaint.tracking_number in csv_result.text

    metrics = client.get("/reports/metrics", headers=headers)
    assert metrics.status_code == 200
    assert metrics.json()["total_complaints"] >= 1
