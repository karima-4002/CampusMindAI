"""Schemas for university document uploads, metadata, and RAG chunks."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DocumentChunkOut(BaseModel):
    """Chunk record linked to a vector in ChromaDB."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    document_id: int
    chunk_index: int
    vector_id: str
    page_number: int | None = None
    content: str
    char_count: int
    embedding_model: str
    created_at: datetime


class DocumentOut(BaseModel):
    """Document metadata and RAG indexing status."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    filename: str
    file_type: str
    file_size: int
    category: str
    description: str | None = None
    page_count: int
    chunk_count: int
    status: str
    error_message: str | None = None
    uploaded_by: int | None = None
    created_at: datetime
    updated_at: datetime


class DocumentDetailOut(DocumentOut):
    """Document metadata along with previewed chunks."""

    chunks: list[DocumentChunkOut] = []


class AdminStatsOut(BaseModel):
    """Aggregate statistics for the administrator dashboard."""

    total_students: int
    active_students: int
    total_documents: int
    indexed_documents: int
    failed_documents: int
    total_chunks: int
    total_conversations: int
    total_messages: int
    vector_count: int
