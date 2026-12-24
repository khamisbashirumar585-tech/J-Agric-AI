import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.phone import normalize_phone
from app.core.security import hash_password
from app.models.entities import User, UserRole


logger = logging.getLogger("jagric.bootstrap")


def ensure_bootstrap_admin(db: Session) -> bool:
    """Create the first super administrator from environment variables.

    Runs on every start but does nothing once a super administrator exists, so it is
    safe to leave configured. Returns True only when an account was created.
    """
    phone = settings.bootstrap_admin_phone.strip()
    password = settings.bootstrap_admin_password
    if not phone or not password:
        return False

    existing = db.scalar(select(User.id).where(User.role == UserRole.SUPER_ADMIN).limit(1))
    if existing is not None:
        return False
    if len(password) < 10:
        logger.error("BOOTSTRAP_ADMIN_PASSWORD must be at least 10 characters; no admin created.")
        return False

    normalized = normalize_phone(phone)
    if db.scalar(select(User.id).where(User.phone == normalized)) is not None:
        logger.error("BOOTSTRAP_ADMIN_PHONE already belongs to a non-admin account; no admin created.")
        return False

    db.add(User(
        full_name=settings.bootstrap_admin_name.strip() or "Platform Administrator",
        phone=normalized,
        password_hash=hash_password(password),
        role=UserRole.SUPER_ADMIN,
        is_active=True,
    ))
    db.commit()
    logger.warning("Created the first super administrator account for %s. Remove BOOTSTRAP_ADMIN_PASSWORD from the environment.", normalized)
    return True
