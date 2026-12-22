"""Google Gemini LLM integration with strict RAG grounding rules."""

from dataclasses import dataclass

from google import genai
from google.genai import types

from backend.core.config import Settings, get_settings
from backend.core.logging_config import logger


class LLMConfigurationError(RuntimeError):
    """Raised when the Gemini API key is missing or unconfigured."""


@dataclass(frozen=True)
class RetrievedContextItem:
    """Context snippet passed to the LLM prompt."""

    source_number: int
    document_title: str
    filename: str
    page_number: int | None
    similarity_score: float
    content: str


STRICT_SYSTEM_INSTRUCTION = """You are the Smart University Assistant, an official academic and campus information assistant.

CRITICAL GROUNDING RULES:
1. Answer ONLY using the facts explicitly present in the "OFFICIAL UNIVERSITY DOCUMENT EXCERPTS" provided below.
2. Do NOT use external general knowledge, assumptions, or guesswork.
3. If the provided excerpts do not contain sufficient information to answer the user's question accurately, you MUST clearly state:
   "I could not find this information in the official university documents currently available in the knowledge base."
4. Do NOT fabricate dates, fees, course codes, policies, rules, phone numbers, or procedures.
5. When answering, cite the supporting source numbers (e.g., [Source 1]) or document titles and page numbers where available.
6. Keep answers clear, well-structured, accurate, and student-friendly."""


class GeminiLLMService:
    """Calls Google Gemini API to generate grounded responses from retrieved context."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def is_configured(self) -> bool:
        """Return True if a non-placeholder GEMINI_API_KEY is present."""
        key = (self.settings.GEMINI_API_KEY or "").strip()
        return bool(key) and not key.startswith("your_")

    @staticmethod
    def build_prompt(
        question: str,
        contexts: list[RetrievedContextItem],
        history: list[tuple[str, str]] | None = None,
    ) -> str:
        """Construct the grounded RAG prompt with optional recent conversation turns."""
        context_blocks: list[str] = []
        for item in contexts:
            page_label = f"Page {item.page_number}" if item.page_number else "TXT Document"
            context_blocks.append(
                f"[Source {item.source_number}] Title: {item.document_title} "
                f"(File: {item.filename}, {page_label}, Relevance: {item.similarity_score:.2f})\n"
                f"{item.content}"
            )

        history_text = ""
        if history:
            formatted_turns = [
                f"{'Student' if role == 'user' else 'Assistant'}: {msg}"
                for role, msg in history[-6:]
            ]
            history_text = "RECENT CONVERSATION HISTORY:\n" + "\n".join(formatted_turns) + "\n\n"

        excerpts_text = "\n\n---\n\n".join(context_blocks)
        return (
            f"OFFICIAL UNIVERSITY DOCUMENT EXCERPTS:\n{excerpts_text}\n\n"
            f"{history_text}"
            f"CURRENT STUDENT QUESTION:\n{question}\n\n"
            "Provide a clear, accurate response strictly grounded in the excerpts above."
        )

    def generate_grounded_answer(
        self,
        question: str,
        contexts: list[RetrievedContextItem],
        history: list[tuple[str, str]] | None = None,
    ) -> tuple[str, str]:
        """Generate an answer strictly from retrieved university context.

        Returns:
            Tuple of (answer_text, model_name).
        """
        if not self.is_configured():
            raise LLMConfigurationError(
                "GEMINI_API_KEY is not configured. Add your Google Gemini API key to the .env file "
                "and restart the backend server."
            )

        prompt = self.build_prompt(question=question, contexts=contexts, history=history)
        client = genai.Client(api_key=self.settings.GEMINI_API_KEY)

        logger.info("Sending grounded RAG prompt to Gemini model=%s", self.settings.GEMINI_MODEL)
        response = client.models.generate_content(
            model=self.settings.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=STRICT_SYSTEM_INSTRUCTION,
                temperature=self.settings.LLM_TEMPERATURE,
                max_output_tokens=self.settings.LLM_MAX_OUTPUT_TOKENS,
            ),
        )
        answer_text = (response.text or "").strip()
        if not answer_text:
            answer_text = (
                "I could not find this information in the official university documents "
                "currently available in the knowledge base."
            )
        return answer_text, self.settings.GEMINI_MODEL
