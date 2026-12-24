import uuid

from app.models.entities import FarmerProfile, User, UserRole, Ward


def make_farmer_profile(db, lga) -> FarmerProfile:
    """Insert a real farmer (user, ward, profile) so complaints satisfy foreign keys on PostgreSQL."""
    user = User(id=uuid.uuid4(), full_name="Fixture Farmer", phone=f"+23479{uuid.uuid4().int % 100000000:08d}", password_hash="unused", role=UserRole.FARMER)
    ward = Ward(id=uuid.uuid4(), lga_id=lga.id, name=f"Fixture Ward {uuid.uuid4().hex[:6]}")
    db.add_all([user, ward])
    db.flush()
    profile = FarmerProfile(
        id=uuid.uuid4(), user_id=user.id, farmer_number=f"JIGFIX-{uuid.uuid4().hex[:8]}",
        lga_id=lga.id, ward_id=ward.id, community="Fixture", farming_type="Crop",
    )
    db.add(profile)
    db.flush()
    return profile
