"""Word (.docx) document & meeting transcript loader."""

import io
from typing import Dict, List
from docx import Document


def load_docx_bytes(content: bytes, default_source: str = "docx_transcript") -> List[Dict]:
    try:
        doc = Document(io.BytesIO(content))
    except Exception as exc:
        raise ValueError(f"Invalid or corrupt DOCX file: {exc}") from exc
    records: List[Dict] = []
    for para in doc.paragraphs:
        text = para.text.strip()
        if len(text) >= 15:
            records.append(
                {
                    "customer_id": None,
                    "feedback_text": text,
                    "source": default_source,
                    "rating": None,
                    "created_at": None,
                }
            )
    return records
