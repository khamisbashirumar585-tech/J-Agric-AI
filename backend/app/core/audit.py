import json
from typing import Any
from uuid import UUID

from fastapi import Request
from sqlalchemy.orm import Session

from app.core.middleware import client_ip
from app.models.entities import AuditLog


def record_audit(
    db: Session,
    *,
    action: str,
    entity_type: str,
    actor_id: UUID | None = None,
    entity_id: UUID | None = None,
    request: Request | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    """Queue an audit entry on the session. The caller commits it with its own change."""
    db.add(AuditLog(
        actor_id=actor_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        ip_address=client_ip(request)[:45] if request is not None else None,
        details=json.dumps(details, default=str) if details else None,
    ))
