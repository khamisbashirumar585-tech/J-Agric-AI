import time
from collections import defaultdict, deque
from collections.abc import Callable
from dataclasses import dataclass

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings


def client_ip(request: Request) -> str:
    """Return the caller's IP address.

    Behind a reverse proxy the socket peer is the proxy, so every visitor would share
    one rate-limit bucket. When ``TRUST_PROXY`` is on we read X-Forwarded-For, taking the
    entry the *trusted proxy appended* (the right-most one) because anything to its left
    can be forged by the client.
    """
    if settings.trust_proxy:
        forwarded = request.headers.get("x-forwarded-for", "")
        parts = [part.strip() for part in forwarded.split(",") if part.strip()]
        if parts:
            return parts[-1]
    return request.client.host if request.client else "unknown"


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(self)"
        response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
        if settings.is_production:
            if response.headers.get("content-type", "").startswith("text/html"):
                # The website itself (only served when FRONTEND_DIR is set). Scripts and styles
                # come from this origin only; inline style attributes are used by the charts.
                response.headers["Content-Security-Policy"] = (
                    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                    "img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self'; "
                    "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
                )
            else:
                # API responses are JSON and file downloads, never pages.
                response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response


@dataclass(frozen=True)
class Rule:
    name: str
    limit: int
    methods: frozenset[str]
    path_prefix: str


def build_rules() -> list[Rule]:
    write_methods = frozenset({"POST", "PUT", "PATCH", "DELETE"})
    return [
        # Credential endpoints: slow down password guessing and account spam.
        Rule("login", settings.auth_rate_limit_per_minute, frozenset({"POST"}), "/auth/login"),
        Rule("register", settings.auth_rate_limit_per_minute, frozenset({"POST"}), "/auth/register"),
        # Public lookups: stop tracking numbers from being enumerated.
        Rule("track", settings.track_rate_limit_per_minute, frozenset({"GET"}), "/complaints/track/"),
        # Each AI call costs money.
        Rule("ai", settings.ai_rate_limit_per_minute, frozenset({"POST"}), "/ai/chat"),
        # Everything else that changes data.
        Rule("write", settings.rate_limit_per_minute, write_methods, "/"),
    ]


class InMemoryRateLimitMiddleware(BaseHTTPMiddleware):
    """Sliding-window limiter kept in process memory.

    Good for a single API instance. If you scale to several instances, move the
    counters to Redis (the rules above stay the same).
    """

    WINDOW_SECONDS = 60

    def __init__(self, app) -> None:
        super().__init__(app)
        self.rules = build_rules()
        self.requests: dict[str, deque[float]] = defaultdict(deque)
        self._last_sweep = time.monotonic()

    def _match(self, request: Request) -> Rule | None:
        for rule in self.rules:
            if request.method in rule.methods and request.url.path.startswith(rule.path_prefix):
                return rule
        return None

    def _sweep(self, now: float) -> None:
        if now - self._last_sweep < 300:
            return
        self._last_sweep = now
        stale = [key for key, bucket in self.requests.items() if not bucket or now - bucket[-1] > self.WINDOW_SECONDS]
        for key in stale:
            del self.requests[key]

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        if request.method == "OPTIONS":
            return await call_next(request)
        rule = self._match(request)
        if rule is None:
            return await call_next(request)

        now = time.monotonic()
        self._sweep(now)
        bucket = self.requests[f"{rule.name}:{client_ip(request)}"]
        while bucket and now - bucket[0] > self.WINDOW_SECONDS:
            bucket.popleft()
        if len(bucket) >= rule.limit:
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Please wait a minute before trying again."},
                headers={"Retry-After": str(self.WINDOW_SECONDS)},
            )
        bucket.append(now)
        return await call_next(request)
