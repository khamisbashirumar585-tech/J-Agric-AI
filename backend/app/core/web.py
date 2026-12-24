"""Serve the built website from the same process as the API ("one server, one address").

When ``FRONTEND_DIR`` points at the website build (the folder containing ``index.html``):

* ``/api/...`` is the API. The prefix is removed before routing, so the API itself is unchanged.
* ``/health`` and ``/ready`` keep working at the top level for the hosting platform.
* Every other GET/HEAD request is answered with the website: a real file if one exists
  (scripts, styles, images), otherwise ``index.html`` so page addresses such as
  ``/login`` or ``/state`` work when typed in or refreshed.
"""
from pathlib import Path
from urllib.parse import unquote

from starlette.responses import FileResponse, PlainTextResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.config import settings

API_PREFIX = "/api"
TOP_LEVEL_API_PATHS = {"/health", "/ready"}


def frontend_directory() -> Path | None:
    if not settings.frontend_dir:
        return None
    directory = Path(settings.frontend_dir).resolve()
    return directory if (directory / "index.html").is_file() else None


class ApiPrefixMiddleware:
    """Outermost layer: marks API requests and strips the ``/api`` prefix."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            path: str = scope["path"]
            if path == API_PREFIX or path.startswith(API_PREFIX + "/"):
                stripped = path[len(API_PREFIX):] or "/"
                scope = {**scope, "path": stripped, "raw_path": stripped.encode(), "jagric_api": True}
            elif path in TOP_LEVEL_API_PATHS:
                scope = {**scope, "jagric_api": True}
        await self.app(scope, receive, send)


class SpaMiddleware:
    """Answers non-API GET/HEAD requests with the website files."""

    def __init__(self, app: ASGIApp, directory: Path) -> None:
        self.app = app
        self.root = directory
        self.index = directory / "index.html"

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope.get("jagric_api") or scope["method"] not in ("GET", "HEAD"):
            await self.app(scope, receive, send)
            return

        requested = unquote(scope["path"]).lstrip("/")
        candidate = (self.root / requested).resolve() if requested else self.index
        if candidate.is_file() and (candidate == self.root or self.root in candidate.parents):
            target = candidate
        elif requested.startswith("assets/") or Path(requested).suffix:
            # A missing script, style or image must be a real 404, not the home page.
            response = PlainTextResponse("Not found", status_code=404)
            await response(scope, receive, send)
            return
        else:
            target = self.index

        immutable = "assets" in target.relative_to(self.root).parts[:1]
        headers = {
            "Cache-Control": "public, max-age=31536000, immutable" if immutable else "no-cache",
        }
        response = FileResponse(target, headers=headers)
        await response(scope, receive, send)
