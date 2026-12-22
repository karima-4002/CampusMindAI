"""End-to-end RAG orchestration service (document ingestion + grounded QA)."""

import re
from dataclasses import dataclass

from sqlalchemy.orm import Session

from backend.core.config import Settings, get_settings
from backend.core.logging_config import logger
from backend.db.models import Document, DocumentChunk
from backend.schemas.chat import SourceCitation
from backend.services.document_processor import DocumentProcessor
from backend.services.embedding_service import EmbeddingService
from backend.services.llm_service import GeminiLLMService, RetrievedContextItem
from backend.services.n8n_service import N8NWebhookService
from backend.services.vector_store import ChromaVectorStore

NO_CONTEXT_REFUSAL = (
    "I could not find this information in the official university documents currently "
    "available in the knowledge base. Please check with the relevant university office "
    "or ask a question covered by the uploaded university documents."
)


@dataclass(frozen=True)
class RAGAnswerResult:
    """Result returned by the RAG query pipeline."""

    answer: str
    grounded: bool
    sources: list[SourceCitation]
    model_used: str | None


class RAGService:
    """Coordinates extraction, chunking, embeddings, vector search, and grounded generation."""

    def __init__(
        self,
        settings: Settings | None = None,
        processor: DocumentProcessor | None = None,
        embedding_service: EmbeddingService | None = None,
        vector_store: ChromaVectorStore | None = None,
        llm_service: GeminiLLMService | None = None,
        n8n_service: N8NWebhookService | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.processor = processor or DocumentProcessor(
            chunk_size=self.settings.CHUNK_SIZE,
            chunk_overlap=self.settings.CHUNK_OVERLAP,
        )
        self.embedding_service = embedding_service or EmbeddingService(self.settings)
        self.vector_store = vector_store or ChromaVectorStore(self.settings)
        self.llm_service = llm_service or GeminiLLMService(self.settings)
        self.n8n_service = n8n_service or N8NWebhookService(self.settings)

    def ingest_document(self, db: Session, document: Document) -> Document:
        """Process a stored document, generate embeddings, and index chunks into ChromaDB."""
        document.status = "processing"
        document.error_message = None
        db.commit()
        db.refresh(document)

        try:
            # 1. Extract text (PyMuPDF for PDF, UTF-8/Latin-1 for TXT)
            pages, total_pages = self.processor.extract(document.file_path, document.file_type)

            # 2. Split text into meaningful overlapping chunks
            chunks = self.processor.chunk_pages(pages)
            if not chunks:
                raise ValueError("Document yielded zero text chunks after processing.")

            # 3. Generate dense vector embeddings for each chunk
            texts = [chunk.content for chunk in chunks]
            embeddings = self.embedding_service.embed_texts(texts)
            model_name = self.embedding_service.model_name

            # Remove any stale chunks/vectors if re-indexing
            self.vector_store.delete_by_document_id(document.id)
            db.query(DocumentChunk).filter(DocumentChunk.document_id == document.id).delete()

            # 4. Prepare ChromaDB payloads and SQLAlchemy DocumentChunk rows
            vector_ids: list[str] = []
            metadatas: list[dict] = []
            db_chunks: list[DocumentChunk] = []

            for chunk in chunks:
                vec_id = f"doc_{document.id}_chunk_{chunk.chunk_index}"
                vector_ids.append(vec_id)
                metadatas.append(
                    {
                        "document_id": document.id,
                        "document_title": document.title,
                        "filename": document.filename,
                        "category": document.category,
                        "chunk_index": chunk.chunk_index,
                        "page_number": chunk.page_number if chunk.page_number is not None else -1,
                    }
                )
                db_chunks.append(
                    DocumentChunk(
                        document_id=document.id,
                        chunk_index=chunk.chunk_index,
                        vector_id=vec_id,
                        page_number=chunk.page_number,
                        content=chunk.content,
                        char_count=chunk.char_count,
                        embedding_model=model_name,
                    )
                )

            # 5. Store vectors in ChromaDB and chunks in SQL database
            self.vector_store.upsert_chunks(
                ids=vector_ids,
                embeddings=embeddings,
                documents=texts,
                metadatas=metadatas,
            )
            db.add_all(db_chunks)

            document.page_count = total_pages
            document.chunk_count = len(chunks)
            document.status = "indexed"
            document.error_message = None
            db.commit()
            db.refresh(document)

            logger.info(
                "Indexed document id=%s ('%s'): %d pages, %d chunks",
                document.id,
                document.filename,
                total_pages,
                len(chunks),
            )
            self.n8n_service.emit_event(
                "document.indexed",
                {
                    "document_id": document.id,
                    "title": document.title,
                    "filename": document.filename,
                    "pages": total_pages,
                    "chunks": len(chunks),
                },
            )
            return document

        except Exception as exc:
            db.rollback()
            logger.exception("Failed to index document id=%s: %s", document.id, exc)
            document.status = "failed"
            document.error_message = str(exc)
            db.commit()
            db.refresh(document)
            return document

    def delete_document_vectors(self, document_id: int) -> None:
        """Delete all vectors belonging to a document from ChromaDB."""
        self.vector_store.delete_by_document_id(document_id)

    @staticmethod
    def _build_retrieval_query(question: str, history: list[tuple[str, str]] | None) -> str:
        """Combine short follow-up questions with the last user turn for better retrieval."""
        if not history:
            return question
        words = question.strip().split()
        pronouns = {"it", "its", "they", "them", "this", "that", "those", "these", "there"}
        has_pronoun = any(w.lower().strip("?.,!") in pronouns for w in words)
        if len(words) <= 7 or has_pronoun:
            prior_user_msgs = [msg for role, msg in history if role == "user"]
            if prior_user_msgs:
                return f"{prior_user_msgs[-1]} {question}"
        return question

    @staticmethod
    def _tokenize(text: str) -> set[str]:
        """Extract normalized alphanumeric tokens (including decimals like 2.00)."""
        return {
            tok.lower()
            for tok in re.findall(r"[a-zA-Z0-9]+(?:\.[a-zA-Z0-9]+)?", text)
            if len(tok) >= 2
        }

    @classmethod
    def _extract_supporting_excerpt(
        cls,
        chunk_text: str,
        question: str,
        answer: str,
        max_chars: int = 480,
    ) -> str:
        """Select the most relevant verbatim contiguous passage from a chunk.

        Never invents or rewrites words; picks the subsection/sentences inside the
        retrieved chunk that best match the student's question and the generated answer.
        """
        raw = chunk_text.strip()
        if not raw:
            return ""

        # Collapse wrapped single newlines inside sentences while keeping section/line breaks
        lines = [ln.strip() for ln in raw.replace("\r\n", "\n").split("\n") if ln.strip()]
        normalized_blocks: list[str] = []
        section_re = re.compile(r"^(?:SECTION\s+\d+|\d+\.\d+\s+|[-*•]\s+)", re.IGNORECASE)

        for ln in lines:
            if not normalized_blocks or section_re.match(ln):
                normalized_blocks.append(ln)
            elif normalized_blocks[-1].endswith((":", ".", "!", "?")):
                normalized_blocks.append(ln)
            else:
                normalized_blocks[-1] = f"{normalized_blocks[-1]} {ln}"

        full_clean = " ".join(normalized_blocks)
        if len(full_clean) <= max_chars:
            return full_clean

        # Split blocks further into sentences so long paragraphs pinpoint the exact evidence
        units: list[str] = []
        for block in normalized_blocks:
            if len(block) <= 220:
                units.append(block)
            else:
                parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", block) if p.strip()]
                units.extend(parts)

        target_tokens = cls._tokenize(question) | cls._tokenize(answer)
        stop_words = {
            "the",
            "and",
            "for",
            "with",
            "that",
            "this",
            "from",
            "are",
            "was",
            "were",
            "can",
            "you",
            "what",
            "when",
            "where",
            "how",
            "who",
            "which",
            "does",
            "must",
            "remain",
            "official",
            "university",
            "documents",
            "based",
            "source",
        }
        keywords = target_tokens - stop_words

        unit_scores: list[float] = []
        for unit in units:
            u_tokens = cls._tokenize(unit)
            overlap = u_tokens & keywords
            # Give extra weight to numbers/decimals (e.g., 2.00, 75%, 3.75) and multi-char terms
            score = sum(2.5 if any(ch.isdigit() for ch in tok) else 1.0 for tok in overlap)
            unit_scores.append(score)

        best_idx = max(range(len(units)), key=lambda i: unit_scores[i])
        if unit_scores[best_idx] == 0:
            cut = full_clean[:max_chars].rsplit(" ", 1)[0].strip()
            return f"{cut}..." if cut else f"{full_clean[:max_chars]}..."

        # If the best unit immediately follows a subsection heading (e.g. "3.2 Academic Standing:"), include it
        start_idx = best_idx
        if start_idx > 0 and units[start_idx - 1].endswith(":") and len(units[start_idx - 1]) <= 90:
            start_idx -= 1

        selected: list[str] = []
        total_len = 0
        for i in range(start_idx, len(units)):
            candidate_len = total_len + len(units[i]) + (1 if selected else 0)
            if selected and candidate_len > max_chars:
                break
            selected.append(units[i])
            total_len = candidate_len

        excerpt = " ".join(selected).strip()
        if len(excerpt) > max_chars:
            cut = excerpt[:max_chars].rsplit(" ", 1)[0].strip()
            excerpt = f"{cut}..." if cut else f"{excerpt[:max_chars]}..."
        elif start_idx + len(selected) < len(units):
            excerpt += "..."

        return excerpt

    @staticmethod
    def _extract_cited_source_numbers(answer_text: str) -> set[int]:
        """Parse [Source N] or [Source 1, Source 2] citations emitted by the LLM."""
        cited: set[int] = set()
        for match in re.finditer(
            r"\[(?:Sources?|Références?)\s*([^\]]+)\]", answer_text, re.IGNORECASE
        ):
            for num in re.findall(r"\d+", match.group(1)):
                cited.add(int(num))
        return cited

    def answer_question(
        self,
        question: str,
        history: list[tuple[str, str]] | None = None,
        top_k: int | None = None,
    ) -> RAGAnswerResult:
        """Run the full RAG retrieval + grounded LLM generation pipeline."""
        effective_top_k = top_k or self.settings.RAG_TOP_K
        retrieval_query = self._build_retrieval_query(question, history)

        # 6-7. Convert student question into an embedding vector
        query_vector = self.embedding_service.embed_query(retrieval_query)

        # 8-9. Perform cosine similarity search and filter by relevance threshold
        raw_hits = self.vector_store.query(query_embedding=query_vector, top_k=effective_top_k)
        relevant_hits = [
            hit
            for hit in raw_hits
            if hit.similarity_score >= self.settings.RAG_SIMILARITY_THRESHOLD
        ]

        if not relevant_hits:
            logger.info(
                "No relevant document chunks above threshold=%.2f for query='%s'",
                self.settings.RAG_SIMILARITY_THRESHOLD,
                question[:80],
            )
            self.n8n_service.emit_event(
                "rag.unanswered_question",
                {
                    "question": question,
                    "top_score": raw_hits[0].similarity_score if raw_hits else 0.0,
                },
            )
            return RAGAnswerResult(
                answer=NO_CONTEXT_REFUSAL,
                grounded=False,
                sources=[],
                model_used=None,
            )

        # 10. Build retrieved context items sorted by similarity score
        contexts: list[RetrievedContextItem] = []
        sorted_hits = sorted(relevant_hits, key=lambda h: h.similarity_score, reverse=True)

        for idx, hit in enumerate(sorted_hits, start=1):
            meta = hit.metadata
            raw_page = meta.get("page_number", -1)
            page_num = (
                int(raw_page) if isinstance(raw_page, (int, float)) and raw_page > 0 else None
            )
            doc_title = str(meta.get("document_title", "University Document"))
            filename = str(meta.get("filename", "unknown"))

            contexts.append(
                RetrievedContextItem(
                    source_number=idx,
                    document_title=doc_title,
                    filename=filename,
                    page_number=page_num,
                    similarity_score=hit.similarity_score,
                    content=hit.content,
                )
            )

        # 11. Generate strictly grounded answer via LLM
        answer_text, model_used = self.llm_service.generate_grounded_answer(
            question=question,
            contexts=contexts,
            history=history,
        )

        # Check if LLM itself determined the excerpts did not contain the answer
        lower_ans = answer_text.lower()
        is_refusal = (
            "could not find this information in the official university documents" in lower_ans
            or "information is not available in the" in lower_ans
        )
        if is_refusal:
            return RAGAnswerResult(
                answer=answer_text,
                grounded=False,
                sources=[],
                model_used=model_used,
            )

        # 12. Align displayed citations strictly with the chunks supporting the answer
        cited_nums = self._extract_cited_source_numbers(answer_text)
        candidate_pairs: list[tuple[int, object]] = []
        if cited_nums:
            for idx, hit in enumerate(sorted_hits, start=1):
                if idx in cited_nums:
                    candidate_pairs.append((idx, hit))
        if not candidate_pairs:
            candidate_pairs = list(enumerate(sorted_hits, start=1))

        top_score = candidate_pairs[0][1].similarity_score
        min_citation_score = max(self.settings.RAG_SIMILARITY_THRESHOLD, top_score - 0.22)
        answer_tokens = self._tokenize(question) | self._tokenize(answer_text)

        citations: list[SourceCitation] = []
        seen_doc_ids: set[int] = set()
        for _idx, hit in candidate_pairs:
            meta = hit.metadata
            doc_id = int(meta.get("document_id", 0))
            if doc_id in seen_doc_ids or hit.similarity_score < min_citation_score:
                continue

            # Ensure the chunk shares actual supporting terms with question/answer
            chunk_tokens = self._tokenize(hit.content)
            if not (chunk_tokens & answer_tokens):
                continue

            seen_doc_ids.add(doc_id)
            raw_page = meta.get("page_number", -1)
            page_num = (
                int(raw_page) if isinstance(raw_page, (int, float)) and raw_page > 0 else None
            )
            doc_title = str(meta.get("document_title", "University Document"))
            filename = str(meta.get("filename", "unknown"))
            category = str(meta.get("category", "General"))
            chunk_idx = int(meta.get("chunk_index", 0))

            excerpt = self._extract_supporting_excerpt(
                chunk_text=hit.content,
                question=question,
                answer=answer_text,
                max_chars=480,
            )
            citations.append(
                SourceCitation(
                    document_id=doc_id,
                    document_title=doc_title,
                    filename=filename,
                    category=category,
                    page_number=page_num,
                    chunk_index=chunk_idx,
                    score=hit.similarity_score,
                    snippet=excerpt,
                )
            )
            if len(citations) >= 3:
                break

        return RAGAnswerResult(
            answer=answer_text,
            grounded=True,
            sources=citations,
            model_used=model_used,
        )
