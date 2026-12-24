import uuid

from fastapi.testclient import TestClient

from app.core.database import engine
from app.main import app
from app.models import Base


Base.metadata.create_all(bind=engine)
client = TestClient(app)


def test_register_login_and_me() -> None:
    phone = f"+23480{uuid.uuid4().int % 100000000:08d}"
    password = "SecurePass123!"

    register = client.post(
        "/auth/register",
        json={
            "full_name": "Test Farmer",
            "phone": phone,
            "password": password,
        },
    )
    assert register.status_code == 201
    assert register.json()["role"] == "farmer"

    login = client.post(
        "/auth/login",
        json={"phone": phone, "password": password},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    me = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me.status_code == 200
    assert me.json()["phone"] == phone


def test_login_rejects_invalid_password() -> None:
    phone = f"+23481{uuid.uuid4().int % 100000000:08d}"
    password = "SecurePass123!"

    client.post(
        "/auth/register",
        json={
            "full_name": "Invalid Password Test",
            "phone": phone,
            "password": password,
        },
    )
    result = client.post(
        "/auth/login",
        json={"phone": phone, "password": "WrongPassword123!"},
    )
    assert result.status_code == 401
