from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core import middleware
from app.core.config import settings
from app.core.middleware import InMemoryRateLimitMiddleware


def build_app(monkeypatch, limit: int, trust_proxy: bool) -> TestClient:
    monkeypatch.setattr(settings, "auth_rate_limit_per_minute", limit)
    monkeypatch.setattr(settings, "trust_proxy", trust_proxy)
    app = FastAPI()
    app.add_middleware(InMemoryRateLimitMiddleware)

    @app.post("/auth/login")
    def login() -> dict[str, str]:
        return {"ok": "yes"}

    return TestClient(app)


def test_login_is_rate_limited_per_client(monkeypatch) -> None:
    client = build_app(monkeypatch, limit=3, trust_proxy=False)
    assert [client.post("/auth/login").status_code for _ in range(4)] == [200, 200, 200, 429]
    assert client.post("/auth/login").headers.get("retry-after") == "60"


def test_behind_a_proxy_each_visitor_gets_their_own_bucket(monkeypatch) -> None:
    client = build_app(monkeypatch, limit=2, trust_proxy=True)
    # The proxy appends the real address last; a forged left-most value must not matter.
    first = {"X-Forwarded-For": "6.6.6.6, 203.0.113.5"}
    assert [client.post("/auth/login", headers=first).status_code for _ in range(3)] == [200, 200, 429]
    other = {"X-Forwarded-For": "6.6.6.6, 203.0.113.9"}
    assert client.post("/auth/login", headers=other).status_code == 200
    spoofed = {"X-Forwarded-For": "1.2.3.4, 203.0.113.5"}
    assert client.post("/auth/login", headers=spoofed).status_code == 429
