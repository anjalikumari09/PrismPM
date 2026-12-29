"""Word (.docx) document & meeting transcript loader."""

import io
from typing import Dict, List
from zipfile import BadZipFile

from docx import Document
from docx.opc.exceptions import PackageNotFoundError


def load_docx_bytes(content: bytes, default_source: str = "docx_transcript") -> List[Dict]:
    try:
        doc = Document(io.BytesIO(content))
    except (BadZipFile, KeyError, PackageNotFoundError, Exception) as exc:
        raise ValueError(f"Could not read the DOCX file; it may be corrupted: {exc}") from exc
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
