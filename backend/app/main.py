import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.administration import router as administration_router
from app.api.ai_assistant import router as ai_assistant_router
from app.api.auth import router as auth_router
from app.api.complaints import router as complaints_router
from app.api.farmer_profiles import router as farmer_profiles_router
from app.api.locations import router as locations_router
from app.api.notifications import router as notifications_router
from app.api.officer_portal import router as officer_portal_router
from app.api.programmes import router as programmes_router
from app.api.reports import router as reports_router
from app.api.staff import router as staff_router
from app.core.bootstrap import ensure_bootstrap_admin
from app.core.config import INSECURE_SECRETS, settings
from app.core.database import SessionLocal, engine
from app.core.middleware import InMemoryRateLimitMiddleware, SecurityHeadersMiddleware
from app.core.web import ApiPrefixMiddleware, SpaMiddleware, frontend_directory

WEB_DIR = frontend_directory()


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("jagric")


def validate_production_settings() -> None:
    problems: list[str] = []
    if settings.secret_key in INSECURE_SECRETS or len(settings.secret_key) < 32:
        problems.append("SECRET_KEY must be a random value of at least 32 characters.")
    # When this service also serves the website, browsers call it from the same address,
    # so cross-origin settings only matter for a separately hosted website.
    if WEB_DIR is None:
        if "*" in settings.allowed_origin_list or not settings.allowed_origin_list:
            problems.append("ALLOWED_ORIGINS must list your website address(es), not '*' or nothing.")
        if all("localhost" in origin or "127.0.0.1" in origin for origin in settings.allowed_origin_list):
            problems.append("ALLOWED_ORIGINS still points only at localhost; set it to your live website address.")
    elif "*" in settings.allowed_origin_list:
        problems.append("ALLOWED_ORIGINS must not be '*'.")
    if settings.database_url.startswith("sqlite"):
        problems.append("DATABASE_URL must point to PostgreSQL in production, not SQLite.")
    if "change-this-password" in settings.database_url:
        problems.append("DATABASE_URL still contains the example password.")
    if settings.ai_provider.lower() == "anthropic" and not settings.anthropic_api_key:
        problems.append("AI_PROVIDER=anthropic requires ANTHROPIC_API_KEY.")
    if problems:
        raise RuntimeError("Unsafe production configuration:\n- " + "\n- ".join(problems))


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.is_production:
        validate_production_settings()
    with SessionLocal() as db:
        try:
            ensure_bootstrap_admin(db)
        except Exception:  # The tables may not exist yet (first run before migrations).
            db.rollback()
            logger.exception("Could not check the bootstrap administrator. Have the migrations been applied?")
    yield


app = FastAPI(
    title=settings.app_name,
    description="J-AGRIC AI agricultural citizen-service platform API",
    version="1.0.0",
    lifespan=lifespan,
    # Interactive API docs list every endpoint; keep them for development only.
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None,
    openapi_url=None if settings.is_production else "/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origin_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["X-Total-Count", "Content-Disposition"],
)
app.add_middleware(InMemoryRateLimitMiddleware)
if WEB_DIR is not None:
    app.add_middleware(SpaMiddleware, directory=WEB_DIR)
app.add_middleware(SecurityHeadersMiddleware)
if WEB_DIR is not None:
    app.add_middleware(ApiPrefixMiddleware)  # outermost: strips /api before anything else runs

for router in (
    auth_router,
    farmer_profiles_router,
    locations_router,
    complaints_router,
    ai_assistant_router,
    officer_portal_router,
    administration_router,
    staff_router,
    programmes_router,
    notifications_router,
    reports_router,
):
    app.include_router(router)


@app.get("/health")
def health() -> dict[str, str]:
    """Liveness: the process is up. Used by the hosting platform's health check."""
    return {"status": "ok", "service": settings.app_name}


@app.get("/ready")
def ready() -> dict[str, str]:
    """Readiness: the process can reach the database."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception:
        logger.exception("Database readiness check failed")
        raise HTTPException(status_code=503, detail="The database is not reachable.")
    return {"status": "ready"}
