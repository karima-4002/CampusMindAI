"""Student RAG chat and conversation history routes."""

import json

from fastapi import APIRouter, Depends, HTTPException, status
from prometheus_client import Counter
from sqlalchemy.orm import Session

from backend.api.deps import get_current_user, get_rag_service
from backend.core.logging_config import logger
from backend.db.models import Conversation, Message, User, utc_now
from backend.db.session import get_db
from backend.schemas.chat import (
    ChatAskRequest,
    ChatAskResponse,
    ConversationDetailOut,
    ConversationSummaryOut,
    MessageOut,
    SourceCitation,
)
from backend.services.llm_service import LLMConfigurationError
from backend.services.rag_service import RAGService

router = APIRouter(prefix="/api/chat", tags=["AI Assistant"])

CHAT_QUESTIONS = Counter(
    "campusmind_chat_questions_total",
    "Questions answered by the RAG assistant",
    ["grounded"],
)


def _serialize_message(msg: Message) -> MessageOut:
    sources: list[SourceCitation] = []
    if msg.sources_json:
        try:
            raw_list = json.loads(msg.sources_json)
            sources = [SourceCitation(**item) for item in raw_list]
        except (ValueError, TypeError):
            sources = []
    return MessageOut(
        id=msg.id,
        conversation_id=msg.conversation_id,
        role=msg.role,
        content=msg.content,
        sources=sources,
        grounded=msg.grounded,
        model_used=msg.model_used,
        created_at=msg.created_at,
    )


def _derive_title(question: str) -> str:
    clean = " ".join(question.strip().split())
    if len(clean) <= 55:
        return clean
    return clean[:52].rstrip() + "..."


@router.post("/ask", response_model=ChatAskResponse)
def ask_assistant(
    payload: ChatAskRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    rag_service: RAGService = Depends(get_rag_service),
) -> ChatAskResponse:
    """Answer a student's question using the RAG pipeline and persist conversation history."""
    question = payload.question.strip()
    if not question:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Question cannot be blank.",
        )

    conversation: Conversation | None = None
    history: list[tuple[str, str]] = []

    if payload.conversation_id is not None:
        conversation = (
            db.query(Conversation)
            .filter(
                Conversation.id == payload.conversation_id,
                Conversation.user_id == current_user.id,
            )
            .first()
        )
        if not conversation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found.",
            )
        prior_msgs = (
            db.query(Message)
            .filter(Message.conversation_id == conversation.id)
            .order_by(Message.created_at.asc())
            .all()
        )
        history = [(m.role, m.content) for m in prior_msgs]
    else:
        conversation = Conversation(
            user_id=current_user.id,
            title=_derive_title(question),
        )
        db.add(conversation)
        db.flush()

    try:
        rag_result = rag_service.answer_question(
            question=question,
            history=history,
            top_k=payload.top_k,
        )
    except LLMConfigurationError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        db.rollback()
        logger.exception("RAG pipeline error for user_id=%s: %s", current_user.id, exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process question through RAG pipeline: {exc}",
        ) from exc

    CHAT_QUESTIONS.labels(grounded=str(bool(rag_result.grounded)).lower()).inc()

    user_msg = Message(
        conversation_id=conversation.id,
        role="user",
        content=question,
        sources_json=None,
        grounded=True,
        model_used=None,
    )
    sources_payload = [s.model_dump() for s in rag_result.sources]
    assistant_msg = Message(
        conversation_id=conversation.id,
        role="assistant",
        content=rag_result.answer,
        sources_json=json.dumps(sources_payload) if sources_payload else None,
        grounded=rag_result.grounded,
        model_used=rag_result.model_used,
    )

    conversation.updated_at = utc_now()
    db.add(user_msg)
    db.add(assistant_msg)
    db.commit()
    db.refresh(conversation)
    db.refresh(user_msg)
    db.refresh(assistant_msg)

    return ChatAskResponse(
        conversation_id=conversation.id,
        conversation_title=conversation.title,
        answer=rag_result.answer,
        grounded=rag_result.grounded,
        sources=rag_result.sources,
        model_used=rag_result.model_used,
        user_message=_serialize_message(user_msg),
        assistant_message=_serialize_message(assistant_msg),
    )


@router.get("/conversations", response_model=list[ConversationSummaryOut])
def list_conversations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ConversationSummaryOut]:
    """List previous conversations belonging to the current student."""
    conversations = (
        db.query(Conversation)
        .filter(Conversation.user_id == current_user.id)
        .order_by(Conversation.updated_at.desc())
        .all()
    )
    return [
        ConversationSummaryOut(
            id=conv.id,
            title=conv.title,
            message_count=len(conv.messages),
            created_at=conv.created_at,
            updated_at=conv.updated_at,
        )
        for conv in conversations
    ]


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailOut)
def get_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConversationDetailOut:
    """Retrieve a single conversation with all messages and source citations."""
    conv = (
        db.query(Conversation)
        .filter(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id,
        )
        .first()
    )
    if not conv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )

    return ConversationDetailOut(
        id=conv.id,
        title=conv.title,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=[_serialize_message(m) for m in conv.messages],
    )


@router.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Delete a conversation belonging to the authenticated user."""
    conv = (
        db.query(Conversation)
        .filter(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id,
        )
        .first()
    )
    if not conv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )
    db.delete(conv)
    db.commit()
    return {"message": "Conversation deleted.", "id": conversation_id}
