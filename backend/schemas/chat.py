"""Schemas for RAG Q&A requests, grounded citations, and conversation history."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class SourceCitation(BaseModel):
    """Document citation returned alongside a grounded AI response."""

    document_id: int
    document_title: str
    filename: str
    category: str = "General"
    page_number: int | None = None
    chunk_index: int
    score: float
    snippet: str


class ChatAskRequest(BaseModel):
    """Student question payload."""

    question: str = Field(..., min_length=2, max_length=2000)
    conversation_id: int | None = None
    top_k: int | None = Field(default=None, ge=1, le=10)


class MessageOut(BaseModel):
    """Single message within a conversation."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    conversation_id: int
    role: str
    content: str
    sources: list[SourceCitation] = []
    grounded: bool = True
    model_used: str | None = None
    created_at: datetime


class ChatAskResponse(BaseModel):
    """Response returned to the student after RAG retrieval and LLM generation."""

    conversation_id: int
    conversation_title: str
    answer: str
    grounded: bool
    sources: list[SourceCitation] = []
    model_used: str | None = None
    user_message: MessageOut
    assistant_message: MessageOut


class ConversationSummaryOut(BaseModel):
    """Conversation header shown in the student's chat history sidebar."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    message_count: int = 0
    created_at: datetime
    updated_at: datetime


class ConversationDetailOut(BaseModel):
    """Full conversation with ordered messages and citations."""

    id: int
    title: str
    created_at: datetime
    updated_at: datetime
    messages: list[MessageOut] = []
