from uuid import UUID

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.ai import AIUnavailableError, get_ai_provider
from app.core.config import settings
from app.core.database import get_db
from app.models.entities import ChatbotConversation, ChatbotMessage, User


router = APIRouter(prefix="/ai", tags=["AI assistant"])


class ChatRequest(BaseModel):
    message: str = Field(min_length=2, max_length=4000)
    language: str = Field(default="en", pattern="^(en|ha)$")
    conversation_id: UUID | None = None


class MessageResponse(BaseModel):
    role: str
    content: str


class ChatResponse(BaseModel):
    conversation_id: str
    reply: str
    provider: str
    disclaimer: str


@router.get("/status")
def assistant_status():
    """Lets the app say honestly whether real AI is connected or the built-in demo answers are in use."""
    provider = get_ai_provider()
    return {"provider": provider.name, "demo_mode": provider.name == "stub"}


@router.post("/chat", response_model=ChatResponse)
def chat(
    request: ChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ChatResponse:
    since = datetime.now(timezone.utc) - timedelta(hours=24)
    used_today = db.scalar(
        select(func.count(ChatbotMessage.id))
        .join(ChatbotConversation, ChatbotConversation.id == ChatbotMessage.conversation_id)
        .where(
            ChatbotConversation.user_id == current_user.id,
            ChatbotMessage.role == "user",
            ChatbotMessage.created_at >= since,
        )
    ) or 0
    if used_today >= settings.ai_daily_message_limit:
        raise HTTPException(
            status_code=429,
            detail="You have reached today's limit for assistant questions. Please try again tomorrow.",
        )

    if request.conversation_id:
        conversation = db.get(ChatbotConversation, request.conversation_id)
        if conversation is None:
            raise HTTPException(status_code=404, detail="Conversation not found.")
        if conversation.user_id != current_user.id:
            raise HTTPException(status_code=403, detail="You cannot access this conversation.")
        conversation.language = request.language
    else:
        title = request.message[:80]
        conversation = ChatbotConversation(
            user_id=current_user.id,
            language=request.language,
            title=title,
        )
        db.add(conversation)
        db.flush()

    previous = db.scalars(
        select(ChatbotMessage)
        .where(ChatbotMessage.conversation_id == conversation.id)
        .order_by(ChatbotMessage.created_at.asc())
    ).all()
    history = [
        {"role": item.role, "content": item.content}
        for item in previous
        if item.role in {"user", "assistant"}
    ]

    db.add(ChatbotMessage(
        conversation_id=conversation.id,
        role="user",
        content=request.message.strip(),
        provider=None,
    ))
    db.flush()

    provider = get_ai_provider()
    provider_name = provider.name
    try:
        reply = provider.reply(request.message.strip(), history, request.language)
    except AIUnavailableError as error:
        db.rollback()
        raise HTTPException(status_code=503, detail=str(error))

    db.add(ChatbotMessage(
        conversation_id=conversation.id,
        role="assistant",
        content=reply,
        provider=provider_name,
    ))
    db.commit()
    db.refresh(conversation)

    disclaimer = (
        "This is general agricultural guidance, not verified official programme information."
        if request.language == "en"
        else "Wannan shawarar gona ta gaba ɗaya ce, ba sanarwa ko shirin gwamnati da aka tabbatar ba."
    )
    return ChatResponse(
        conversation_id=str(conversation.id),
        reply=reply,
        provider=provider_name,
        disclaimer=disclaimer,
    )


@router.get("/conversations")
def conversations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = db.scalars(
        select(ChatbotConversation)
        .where(ChatbotConversation.user_id == current_user.id)
        .order_by(ChatbotConversation.updated_at.desc())
    ).all()
    return [
        {
            "id": str(row.id),
            "title": row.title,
            "language": row.language,
            "created_at": row.created_at,
        }
        for row in rows
    ]


@router.get("/conversations/{conversation_id}/messages", response_model=list[MessageResponse])
def conversation_messages(
    conversation_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    conversation = db.get(ChatbotConversation, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    if conversation.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="You cannot access this conversation.")
    rows = db.scalars(
        select(ChatbotMessage)
        .where(ChatbotMessage.conversation_id == conversation_id)
        .order_by(ChatbotMessage.created_at.asc())
    ).all()
    return [MessageResponse(role=row.role, content=row.content) for row in rows]
