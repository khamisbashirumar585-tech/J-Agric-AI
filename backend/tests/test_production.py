"""Behaviour that matters once the platform is live: permissions, staff accounts, uploads, privacy."""
import uuid

from fastapi.testclient import TestClient

from app.core.bootstrap import ensure_bootstrap_admin
from app.core.config import normalize_database_url, settings
from app.core.database import SessionLocal
from app.core.security import create_access_token
from app.main import app
from app.models.entities import LocalGovernmentArea, User, UserRole, Ward

client = TestClient(app)
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


def auth(user_id, role: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user_id, role)}"}


def make_lga(label: str) -> tuple[uuid.UUID, uuid.UUID]:
    with SessionLocal() as db:
        lga = LocalGovernmentArea(id=uuid.uuid4(), name=f"{label} {uuid.uuid4().hex[:6]}", code=f"P-{uuid.uuid4().hex[:8]}", is_active=True)
        ward = Ward(id=uuid.uuid4(), lga=lga, name="Ward One")
        db.add_all([lga, ward])
        db.commit()
        return lga.id, ward.id


def make_user(role: UserRole, lga_id=None, password_hash: str = "unused") -> User:
    with SessionLocal() as db:
        user = User(
            id=uuid.uuid4(),
            full_name=f"{role.value} test",
            phone=f"+23481{uuid.uuid4().int % 100000000:08d}",
            password_hash=password_hash,
            role=role,
            managed_lga_id=lga_id if role == UserRole.LGA_ADMIN else None,
        )
        db.add(user)
        db.commit()
        return user


def register_farmer(lga_id, ward_id) -> tuple[dict[str, str], str]:
    phone = f"+23482{uuid.uuid4().int % 100000000:08d}"
    assert client.post("/auth/register", json={"full_name": "Prod Farmer", "phone": phone, "password": "SecurePass123!"}).status_code == 201
    token = client.post("/auth/login", json={"phone": phone, "password": "SecurePass123!"}).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.post("/farmers/me", headers=headers, json={"lga_id": str(lga_id), "ward_id": str(ward_id), "community": "Prod Community", "farming_type": "Crop"}).status_code == 201
    return headers, phone


def submit_complaint(headers, lga_id, ward_id) -> dict:
    response = client.post("/complaints", headers=headers, json={
        "title": "Broken irrigation canal", "category": "Irrigation infrastructure",
        "description": "The main canal has collapsed and no water reaches our plots.",
        "lga_id": str(lga_id), "ward_id": str(ward_id), "community": "Prod Community",
    })
    assert response.status_code == 201, response.text
    return response.json()


def test_database_url_is_normalised_for_hosting_providers() -> None:
    assert normalize_database_url("postgres://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert normalize_database_url("postgresql://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert normalize_database_url("postgresql+psycopg://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert normalize_database_url("sqlite:///x.db") == "sqlite:///x.db"


def test_bootstrap_admin_is_created_once(monkeypatch) -> None:
    with SessionLocal() as db:
        already = db.query(User).filter(User.role == UserRole.SUPER_ADMIN).first() is not None
    monkeypatch.setattr(settings, "bootstrap_admin_phone", "08099990001")
    monkeypatch.setattr(settings, "bootstrap_admin_password", "a-long-bootstrap-password")
    with SessionLocal() as db:
        created = ensure_bootstrap_admin(db)
        assert created is (not already)
        assert ensure_bootstrap_admin(db) is False


def test_staff_creation_respects_hierarchy() -> None:
    lga_a, _ = make_lga("Staff A")
    lga_b, _ = make_lga("Staff B")
    state = make_user(UserRole.STATE_ADMIN)
    lga_admin = make_user(UserRole.LGA_ADMIN, lga_a)
    payload = {"full_name": "New Officer", "phone": f"0803{uuid.uuid4().int % 10000000:07d}", "password": "InitialPass123", "role": "extension_officer"}

    # An LGA admin can only add officers, and only inside their own LGA (the lga_id they send is ignored).
    made = client.post("/staff", headers=auth(lga_admin.id, "lga_admin"), json={**payload, "lga_id": str(lga_b)})
    assert made.status_code == 201, made.text
    assert made.json()["lga_id"] == str(lga_a)
    assert made.json()["employee_number"].startswith("EO-")
    assert client.post("/staff", headers=auth(lga_admin.id, "lga_admin"), json={**payload, "phone": "0803" + "1" * 7, "role": "state_admin"}).status_code == 403

    # A state admin cannot mint another state admin or a super admin.
    assert client.post("/staff", headers=auth(state.id, "state_admin"), json={**payload, "phone": "0803" + "2" * 7, "role": "super_admin"}).status_code == 403
    # Farmers cannot use the endpoint at all.
    farmer = make_user(UserRole.FARMER)
    assert client.post("/staff", headers=auth(farmer.id, "farmer"), json=payload).status_code == 403

    # The new officer can sign in with the initial password.
    login = client.post("/auth/login", json={"phone": payload["phone"], "password": payload["password"]})
    assert login.status_code == 200 and login.json()["role"] == "extension_officer"


def test_lga_admin_cannot_touch_other_lga_complaints() -> None:
    lga_a, ward_a = make_lga("Scope A")
    lga_b, _ = make_lga("Scope B")
    farmer_headers, _ = register_farmer(lga_a, ward_a)
    complaint = submit_complaint(farmer_headers, lga_a, ward_a)
    other_admin = make_user(UserRole.LGA_ADMIN, lga_b)
    own_admin = make_user(UserRole.LGA_ADMIN, lga_a)

    outsider = auth(other_admin.id, "lga_admin")
    assert client.get(f"/complaints/{complaint['id']}", headers=outsider).status_code == 403
    assert client.patch(f"/complaints/{complaint['id']}/status", headers=outsider, json={"status": "resolved", "note": "closing it"}).status_code == 403

    insider = auth(own_admin.id, "lga_admin")
    detail = client.get(f"/complaints/{complaint['id']}", headers=insider)
    assert detail.status_code == 200 and detail.json()["farmer"]["phone"]
    updated = client.patch(f"/complaints/{complaint['id']}/status", headers=insider, json={"status": "under_review", "note": "We are reviewing this."})
    assert updated.status_code == 200 and updated.json()["status"] == "under_review"

    # The farmer was told, and rejection needs the explanation stored for them.
    notes = client.get("/notifications", headers=farmer_headers).json()
    assert any("under review" in item["message"] for item in notes)
    rejected = client.patch(f"/complaints/{complaint['id']}/status", headers=insider, json={"status": "rejected", "note": "Duplicate of an earlier case."})
    assert rejected.json()["rejection_reason"] == "Duplicate of an earlier case."


def test_unassigned_officer_cannot_update_complaint() -> None:
    lga, ward = make_lga("Officer scope")
    farmer_headers, _ = register_farmer(lga, ward)
    complaint = submit_complaint(farmer_headers, lga, ward)
    admin = make_user(UserRole.LGA_ADMIN, lga)
    made = client.post("/staff", headers=auth(admin.id, "lga_admin"), json={
        "full_name": "Field Officer", "phone": f"0805{uuid.uuid4().int % 10000000:07d}", "password": "InitialPass123", "role": "extension_officer",
    }).json()
    officer_headers = auth(made["id"], "extension_officer")

    assert client.patch(f"/complaints/{complaint['id']}/status", headers=officer_headers, json={"status": "resolved", "note": "Not mine yet"}).status_code == 403

    officers = client.get("/officer/officers", headers=auth(admin.id, "lga_admin")).json()
    officer_id = next(item["officer_id"] for item in officers if item["full_name"] == "Field Officer")
    assert client.post(f"/officer/complaints/{complaint['id']}/assign", headers=auth(admin.id, "lga_admin"), json={"officer_id": officer_id}).status_code == 200

    # Once assigned the officer may work the case, but not reject it.
    assert client.patch(f"/complaints/{complaint['id']}/status", headers=officer_headers, json={"status": "investigation_in_progress", "note": "On my way to inspect."}).status_code == 200
    assert client.patch(f"/complaints/{complaint['id']}/status", headers=officer_headers, json={"status": "rejected", "note": "Officers cannot reject"}).status_code == 403


def test_public_tracking_hides_private_details_and_internal_notes() -> None:
    lga, ward = make_lga("Privacy")
    farmer_headers, _ = register_farmer(lga, ward)
    complaint = submit_complaint(farmer_headers, lga, ward)
    admin = make_user(UserRole.LGA_ADMIN, lga)
    client.patch(f"/complaints/{complaint['id']}/status", headers=auth(admin.id, "lga_admin"), json={"note": "Internal: suspect the contractor.", "visible_to_farmer": False})

    public = client.get(f"/complaints/track/{complaint['tracking_number']}")
    assert public.status_code == 200
    body = public.json()
    for private_field in ("description", "location", "community", "rejection_reason", "farmer"):
        assert private_field not in body
    assert "contractor" not in public.text

    farmer_view = client.get(f"/complaints/{complaint['id']}", headers=farmer_headers).json()
    assert all("contractor" not in item["note"] for item in farmer_view["updates"])
    staff_view = client.get(f"/complaints/{complaint['id']}", headers=auth(admin.id, "lga_admin")).json()
    assert any("contractor" in item["note"] for item in staff_view["updates"])


def test_attachment_upload_validation_and_access() -> None:
    lga, ward = make_lga("Uploads")
    farmer_headers, _ = register_farmer(lga, ward)
    other_headers, _ = register_farmer(lga, ward)
    complaint = submit_complaint(farmer_headers, lga, ward)
    url = f"/complaints/{complaint['id']}/attachments"

    ok = client.post(url, headers=farmer_headers, files={"file": ("photo.png", PNG, "image/png")})
    assert ok.status_code == 201, ok.text
    attachment = ok.json()
    # A file claiming to be an image but with other content is rejected, whatever its name or declared type.
    assert client.post(url, headers=farmer_headers, files={"file": ("evil.png", b"<script>alert(1)</script>", "image/png")}).status_code == 400
    assert client.post(url, headers=farmer_headers, files={"file": ("empty.png", b"", "image/png")}).status_code == 400
    # Another farmer can neither add to nor read this complaint's files.
    assert client.post(url, headers=other_headers, files={"file": ("x.png", PNG, "image/png")}).status_code == 403
    assert client.get(f"{url}/{attachment['id']}", headers=other_headers).status_code == 403

    download = client.get(f"{url}/{attachment['id']}", headers=farmer_headers)
    assert download.status_code == 200 and download.content == PNG and download.headers["content-type"] == "image/png"
    assert client.get(f"{url}/{attachment['id']}").status_code == 401


def test_only_state_level_may_publish_programmes_and_lga_toggle() -> None:
    lga, _ = make_lga("Programmes")
    lga_admin = make_user(UserRole.LGA_ADMIN, lga)
    state = make_user(UserRole.STATE_ADMIN)
    body = {"title": "Dry season seed support", "description": "Improved seed for registered dry-season farmers.", "responsible_department": "Ministry of Agriculture", "publish": True}
    assert client.post("/programmes", headers=auth(lga_admin.id, "lga_admin"), json=body).status_code == 403
    assert client.post("/programmes", headers=auth(state.id, "state_admin"), json=body).status_code == 201
    assert client.patch(f"/administration/lgas/{lga}", headers=auth(lga_admin.id, "lga_admin"), json={"is_active": False}).status_code == 403
    toggled = client.patch(f"/administration/lgas/{lga}", headers=auth(state.id, "state_admin"), json={"is_active": False})
    assert toggled.status_code == 200 and toggled.json()["is_active"] is False


def test_csv_export_neutralises_spreadsheet_formulas() -> None:
    lga, ward = make_lga("CSV")
    farmer_headers, _ = register_farmer(lga, ward)
    created = client.post("/complaints", headers=farmer_headers, json={
        "title": "=HYPERLINK(\"http://evil.example\",\"click\")", "category": "Other",
        "description": "A title that tries to become a spreadsheet formula.", "lga_id": str(lga), "ward_id": str(ward),
    })
    assert created.status_code == 201
    admin = make_user(UserRole.LGA_ADMIN, lga)
    csv_text = client.get("/reports/complaints.csv", headers=auth(admin.id, "lga_admin")).text
    assert "'=HYPERLINK" in csv_text
    assert ',=HYPERLINK' not in csv_text


def test_login_failures_do_not_reveal_which_part_was_wrong() -> None:
    lga, ward = make_lga("Login")
    _, phone = register_farmer(lga, ward)
    wrong_password = client.post("/auth/login", json={"phone": phone, "password": "WrongPassword1"})
    unknown_phone = client.post("/auth/login", json={"phone": "+2348000000000", "password": "WrongPassword1"})
    garbage_phone = client.post("/auth/login", json={"phone": "not-a-phone", "password": "x"})
    assert wrong_password.status_code == unknown_phone.status_code == garbage_phone.status_code == 401
    assert wrong_password.json() == unknown_phone.json() == garbage_phone.json()


def test_health_endpoints() -> None:
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/ready").json()["status"] == "ready"


def test_ai_status_and_daily_limit(monkeypatch) -> None:
    lga, ward = make_lga("AI")
    headers, _ = register_farmer(lga, ward)
    assert client.get("/ai/status").json() == {"provider": "stub", "demo_mode": True}
    monkeypatch.setattr(settings, "ai_daily_message_limit", 1)
    assert client.post("/ai/chat", headers=headers, json={"message": "How do I irrigate millet?", "language": "en"}).status_code == 200
    limited = client.post("/ai/chat", headers=headers, json={"message": "And maize?", "language": "en"})
    assert limited.status_code == 429
