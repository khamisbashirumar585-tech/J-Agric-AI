from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.database import get_db
from app.models.entities import Notification, User


router = APIRouter(prefix="/notifications", tags=["notifications"])


class NotificationResponse(BaseModel):
    id: str
    title: str
    message: str
    type: str
    related_entity_type: str | None
    related_entity_id: str | None
    read_at: datetime | None
    created_at: datetime


@router.get("", response_model=list[NotificationResponse])
def list_notifications(
    limit: int = Query(default=100, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    notifications = db.scalars(
        select(Notification)
        .where(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(limit)
    ).all()
    return [
        NotificationResponse(
            id=str(item.id),
            title=item.title,
            message=item.message,
            type=item.type,
            related_entity_type=item.related_entity_type,
            related_entity_id=str(item.related_entity_id) if item.related_entity_id else None,
            read_at=item.read_at,
            created_at=item.created_at,
        )
        for item in notifications
    ]


@router.get("/unread/count")
def unread_count(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    count = db.scalar(
        select(func.count(Notification.id)).where(
            Notification.user_id == current_user.id,
            Notification.read_at.is_(None),
        )
    )
    return {"count": count or 0}


@router.post("/read-all")
def mark_all_read(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    db.execute(
        update(Notification)
        .where(Notification.user_id == current_user.id, Notification.read_at.is_(None))
        .values(read_at=datetime.now(timezone.utc))
    )
    db.commit()
    return {"count": 0}


@router.patch("/{notification_id}/read", response_model=NotificationResponse)
def mark_read(
    notification_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    notification = db.get(Notification, notification_id)
    if notification is None or notification.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Notification not found.")
    if notification.read_at is None:
        notification.read_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(notification)
    return NotificationResponse(
        id=str(notification.id),
        title=notification.title,
        message=notification.message,
        type=notification.type,
        related_entity_type=notification.related_entity_type,
        related_entity_id=str(notification.related_entity_id) if notification.related_entity_id else None,
        read_at=notification.read_at,
        created_at=notification.created_at,
    )
