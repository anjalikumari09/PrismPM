"""PDF document & transcript feedback loader."""

import io
from typing import Dict, List
from pypdf import PdfReader
from pypdf.errors import PyPdfError


def extract_text_from_pdf_bytes(content: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(content))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages)
    except (PyPdfError, Exception) as exc:
        raise ValueError(f"Could not read the PDF file; it may be corrupted: {exc}") from exc


def load_pdf_bytes(content: bytes, default_source: str = "pdf_transcript") -> List[Dict]:
    """Split extracted PDF paragraphs/lines into feedback or transcript records."""
    full_text = extract_text_from_pdf_bytes(content)
    chunks = [line.strip() for line in full_text.splitlines() if len(line.strip()) >= 15]
    return [
        {
            "customer_id": None,
            "feedback_text": chunk,
            "source": default_source,
            "rating": None,
            "created_at": None,
        }
        for chunk in chunks
    ]
