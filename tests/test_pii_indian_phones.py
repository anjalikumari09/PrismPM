"""Indian phone formats must be redacted without touching ordinary numbers."""

import pytest

from preprocessing.pii_redaction import redact_pii


@pytest.mark.parametrize("phone", ["+91 98765 43210", "+91-98765-43210", "+919876543210", "098765 43210", "98765 43210", "9876543210"])
def test_indian_phone_is_redacted(phone):
    redacted, changed = redact_pii(f"Call me on {phone} about billing")
    assert changed is True
    assert redacted == "Call me on [PHONE_REDACTED] about billing"


@pytest.mark.parametrize("text", ["Rated 4.5 by 12000 users", "It costs 49999 INR per year", "Broken since 2026-12-28", "Ticket 12928822 is open"])
def test_ordinary_numbers_are_kept(text):
    assert redact_pii(text) == (text, False)
