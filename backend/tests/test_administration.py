import uuid

from fastapi.testclient import TestClient

from app.core.database import engine, SessionLocal
from app.core.security import create_access_token
from app.main import app
from tests.helpers import make_farmer_profile
from app.models import Base
from app.models.entities import (
    Complaint,
    ComplaintStatus,
    LocalGovernmentArea,
    User,
    UserRole,
)


Base.metadata.create_all(bind=engine)
client = TestClient(app)


def test_lga_summary_is_scoped_and_state_summary_is_global() -> None:
    db = SessionLocal()
    run = uuid.uuid4().hex[:8]
    lga_a = LocalGovernmentArea(id=uuid.uuid4(), name=f"Admin LGA A {run}", code=f"AA-{run}", is_active=True)
    lga_b = LocalGovernmentArea(id=uuid.uuid4(), name=f"Admin LGA B {run}", code=f"BB-{run}", is_active=True)
    lga_admin = User(
        id=uuid.uuid4(),
        full_name="LGA Admin",
        phone=f"+234750{uuid.uuid4().int % 10000000:07d}",
        password_hash="unused",
        role=UserRole.LGA_ADMIN,
        managed_lga_id=lga_a.id,
    )
    state_admin = User(
        id=uuid.uuid4(),
        full_name="State Admin",
        phone=f"+234751{uuid.uuid4().int % 10000000:07d}",
        password_hash="unused",
        role=UserRole.STATE_ADMIN,
    )
    db.add_all([lga_a, lga_b, lga_admin, state_admin])
    db.flush()
    farmer_a = make_farmer_profile(db, lga_a)
    farmer_b = make_farmer_profile(db, lga_b)
    db.add_all([
        Complaint(
            id=uuid.uuid4(),
            tracking_number=f"A-{uuid.uuid4().hex[:8]}",
            farmer_profile_id=farmer_a.id,
            title="LGA A complaint",
            category="Irrigation",
            description="A complaint from LGA A for scope verification.",
            lga_id=lga_a.id,
            status=ComplaintStatus.RESOLVED,
        ),
        Complaint(
            id=uuid.uuid4(),
            tracking_number=f"B-{uuid.uuid4().hex[:8]}",
            farmer_profile_id=farmer_b.id,
            title="LGA B complaint",
            category="Fertilizer",
            description="A complaint from LGA B for scope verification.",
            lga_id=lga_b.id,
            status=ComplaintStatus.SUBMITTED,
        ),
    ])
    db.commit()
    db.close()

    lga_result = client.get(
        "/administration/summary",
        headers={"Authorization": f"Bearer {create_access_token(lga_admin.id, 'lga_admin')}"},
    )
    assert lga_result.status_code == 200
    assert lga_result.json()["complaints"] == 1
    assert lga_result.json()["resolved_complaints"] == 1

    state_result = client.get(
        "/administration/summary",
        headers={"Authorization": f"Bearer {create_access_token(state_admin.id, 'state_admin')}"},
    )
    assert state_result.status_code == 200
    # State level sees every LGA, so at least both of the complaints created above.
    assert state_result.json()["complaints"] >= 2
