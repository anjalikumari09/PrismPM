"""Corrupt documents must raise ValueError, which the upload route returns as HTTP 400."""

import pytest

from ingestion.router import extract_records_from_file


@pytest.mark.parametrize("filename", ["broken.pdf", "broken.docx"])
@pytest.mark.parametrize("content", [b"", b"this is not a real document"])
def test_corrupt_document_raises_value_error(filename, content):
    with pytest.raises(ValueError):
        extract_records_from_file(filename, content)
