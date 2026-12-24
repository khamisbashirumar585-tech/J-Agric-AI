"""Tests for serving the website and the API from one server."""
from pathlib import Path

from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from app.core.web import ApiPrefixMiddleware, SpaMiddleware


def make_client(tmp_path: Path) -> TestClient:
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<html>home</html>")
    (tmp_path / "assets" / "app.js").write_text("console.log(1)")
    (tmp_path / "favicon.svg").write_text("<svg/>")
    (tmp_path.parent / "secret.txt").write_text("top secret")

    async def login(request):
        return JSONResponse({"api": "login", "path": request.url.path})

    async def health(request):
        return JSONResponse({"status": "ok"})

    api = Starlette(routes=[Route("/auth/login", login, methods=["POST"]), Route("/health", health), Route("/complaints/mine", login)])
    api.add_middleware(SpaMiddleware, directory=tmp_path)
    api.add_middleware(ApiPrefixMiddleware)
    return TestClient(api)


def test_api_lives_under_api_prefix(tmp_path):
    client = make_client(tmp_path)
    response = client.post("/api/auth/login")
    assert response.status_code == 200 and response.json()["path"] == "/auth/login"


def test_health_works_at_top_level_and_under_prefix(tmp_path):
    client = make_client(tmp_path)
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/api/health").json() == {"status": "ok"}


def test_page_addresses_return_the_website(tmp_path):
    client = make_client(tmp_path)
    for path in ("/", "/login", "/state", "/complaints/track", "/complaints/mine"):
        response = client.get(path)
        assert response.status_code == 200 and "home" in response.text, path
        assert response.headers["cache-control"] == "no-cache"


def test_assets_are_served_and_cached_but_missing_files_are_404(tmp_path):
    client = make_client(tmp_path)
    asset = client.get("/assets/app.js")
    assert asset.status_code == 200 and "immutable" in asset.headers["cache-control"]
    assert client.get("/favicon.svg").status_code == 200
    assert client.get("/assets/missing.js").status_code == 404
    assert client.get("/nothing.png").status_code == 404


def test_cannot_read_files_outside_the_website_folder(tmp_path):
    client = make_client(tmp_path)
    for path in ("/../secret.txt", "/%2e%2e/secret.txt", "/assets/../../secret.txt"):
        response = client.get(path)
        assert "top secret" not in response.text, path


def test_non_get_requests_outside_api_do_not_get_the_website(tmp_path):
    client = make_client(tmp_path)
    assert client.post("/login").status_code in (404, 405)
