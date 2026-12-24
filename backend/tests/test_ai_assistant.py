import os
import uuid

os.environ["AI_PROVIDER"] = "stub"

from fastapi.testclient import TestClient

from app.core.database import engine
from app.main import app
from app.models import Base


Base.metadata.create_all(bind=engine)
client = TestClient(app)


def test_stub_chat_persists_conversation_and_messages() -> None:
    phone = f"+234730{uuid.uuid4().int % 10000000:07d}"
    registered = client.post(
        "/auth/register",
        json={"full_name": "AI Test Farmer", "phone": phone, "password": "SecurePass123!"},
    )
    assert registered.status_code == 201
    login = client.post(
        "/auth/login",
        json={"phone": phone, "password": "SecurePass123!"},
    )
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    first = client.post(
        "/ai/chat",
        headers=headers,
        json={"message": "How should I prepare fertilizer for maize?", "language": "en"},
    )
    assert first.status_code == 200
    data = first.json()
    assert data["provider"] == "stub"
    assert "general agricultural guidance" in data["disclaimer"]
    conversation_id = data["conversation_id"]

    follow_up = client.post(
        "/ai/chat",
        headers=headers,
        json={
            "message": "What about irrigation?",
            "language": "en",
            "conversation_id": conversation_id,
        },
    )
    assert follow_up.status_code == 200

    messages = client.get(
        f"/ai/conversations/{conversation_id}/messages",
        headers=headers,
    )
    assert messages.status_code == 200
    assert len(messages.json()) == 4
