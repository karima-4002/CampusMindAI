"""Document extraction (PyMuPDF for PDF, UTF-8/Latin-1 for TXT) and chunking."""

import re
from dataclasses import dataclass
from pathlib import Path

import pymupdf


@dataclass(frozen=True)
class ExtractedPage:
    """Extracted text for a single document page (or full TXT file)."""

    page_number: int | None
    text: str


@dataclass(frozen=True)
class ProcessedChunk:
    """Single text chunk ready for embedding and vector indexing."""

    chunk_index: int
    page_number: int | None
    content: str
    char_count: int


class DocumentProcessor:
    """Extracts clean text from PDF/TXT files and splits into overlapping chunks."""

    def __init__(self, chunk_size: int = 800, chunk_overlap: int = 150) -> None:
        if chunk_overlap >= chunk_size:
            raise ValueError("chunk_overlap must be strictly smaller than chunk_size")
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    @staticmethod
    def _clean_text(raw_text: str) -> str:
        """Normalize line endings, strip decorative PDF separators, and preserve paragraphs."""
        text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
        # Remove decorative divider lines like ======, ------, ______
        text = re.sub(r"(?m)^[ \t]*[=\-_*~]{3,}[ \t]*$", "", text)
        # Remove repeating PDF header banners like "DOCUMENT TITLE | Page 1"
        text = re.sub(r"(?m)^[^\n]{3,100}\|\s*Page\s+\d+[ \t]*$", "", text)
        # Remove inline repeated separator runs (e.g., ==== or ----)
        text = re.sub(r"[=\-_]{4,}", " ", text)
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    def extract(self, file_path: str | Path, file_type: str) -> tuple[list[ExtractedPage], int]:
        """Extract text from a PDF or TXT file.

        Returns:
            Tuple of (non-empty ExtractedPage list, total page_count).
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"Document file not found: {path}")

        normalized_type = file_type.lower().lstrip(".")
        if normalized_type == "pdf":
            return self._extract_pdf(path)
        if normalized_type == "txt":
            return self._extract_txt(path)
        raise ValueError(f"Unsupported file type: {file_type}")

    def _extract_pdf(self, path: Path) -> tuple[list[ExtractedPage], int]:
        pages: list[ExtractedPage] = []
        with pymupdf.open(path) as doc:
            total_pages = len(doc)
            for idx, page in enumerate(doc, start=1):
                cleaned = self._clean_text(page.get_text("text"))
                if cleaned:
                    pages.append(ExtractedPage(page_number=idx, text=cleaned))
        if not pages:
            raise ValueError(
                "No extractable text found in PDF. Scanned image-only PDFs are not supported without OCR."
            )
        return pages, total_pages

    def _extract_txt(self, path: Path) -> tuple[list[ExtractedPage], int]:
        raw: str
        try:
            raw = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            raw = path.read_text(encoding="latin-1")

        cleaned = self._clean_text(raw)
        if not cleaned:
            raise ValueError("The uploaded TXT file is empty.")
        return [ExtractedPage(page_number=None, text=cleaned)], 1

    def _split_long_segment(self, text: str) -> list[str]:
        """Split text exceeding chunk_size along sentence or word boundaries."""
        sentences = re.split(r"(?<=[.!?])\s+", text)
        segments: list[str] = []
        current = ""

        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue
            if len(sentence) > self.chunk_size:
                if current:
                    segments.append(current)
                    current = ""
                words = sentence.split(" ")
                buf = ""
                for word in words:
                    candidate = f"{buf} {word}".strip() if buf else word
                    if len(candidate) <= self.chunk_size:
                        buf = candidate
                    else:
                        if buf:
                            segments.append(buf)
                        buf = word
                if buf:
                    segments.append(buf)
                continue

            candidate = f"{current} {sentence}".strip() if current else sentence
            if len(candidate) <= self.chunk_size:
                current = candidate
            else:
                if current:
                    segments.append(current)
                current = sentence

        if current:
            segments.append(current)
        return segments

    def chunk_pages(self, pages: list[ExtractedPage]) -> list[ProcessedChunk]:
        """Split extracted pages into overlapping semantic chunks preserving page numbers."""
        chunks: list[ProcessedChunk] = []
        chunk_idx = 0

        for page in pages:
            paragraphs = [p.strip() for p in page.text.split("\n\n") if p.strip()]
            atomic_units: list[str] = []
            for para in paragraphs:
                if len(para) <= self.chunk_size:
                    atomic_units.append(para)
                else:
                    atomic_units.extend(self._split_long_segment(para))

            page_chunks: list[str] = []
            current = ""
            for unit in atomic_units:
                candidate = f"{current}\n\n{unit}".strip() if current else unit
                if len(candidate) <= self.chunk_size:
                    current = candidate
                else:
                    if current:
                        page_chunks.append(current)
                        overlap_tail = current[-self.chunk_overlap :].strip()
                        # Trim overlap to nearest word boundary
                        if " " in overlap_tail and len(current) > self.chunk_overlap:
                            overlap_tail = overlap_tail.split(" ", 1)[1].strip()
                        combined = f"{overlap_tail}\n\n{unit}".strip() if overlap_tail else unit
                        if len(combined) <= self.chunk_size:
                            current = combined
                        else:
                            current = unit
                    else:
                        current = unit

            if current:
                page_chunks.append(current)

            for content in page_chunks:
                chunks.append(
                    ProcessedChunk(
                        chunk_index=chunk_idx,
                        page_number=page.page_number,
                        content=content,
                        char_count=len(content),
                    )
                )
                chunk_idx += 1

        return chunks
