"""PII redaction utilities to protect customer privacy in feedback and transcripts."""

import re
from typing import Tuple

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
SSN_OR_CARD_RE = re.compile(r"\b(?:\d{3}-\d{2}-\d{4}|\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4})\b")
IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")

# Indian mobile numbers (+91 / 0 prefix, 5+5 or 10 digits) and North American / international numbers.
# Uses negative lookbehind/lookahead on alphanumerics/underscores so review IDs (e.g. rev_9876543210),
# prices ($19.99), ratings (4.5), and ISO dates (2026-11-01) are never matched.
INDIAN_PHONE_RE = re.compile(
    r"(?<![A-Za-z0-9_])(?:\+91[\s.-]?|91[\s.-]|0[\s.-]?)[6-9]\d{4}[\s.-]?\d{5}(?![A-Za-z0-9_])"
    r"|(?<![A-Za-z0-9_$.,/-])[6-9]\d{4}[\s.-]\d{5}(?![A-Za-z0-9_])"
    r"|(?<![A-Za-z0-9_$.,/-])[6-9]\d{9}(?![A-Za-z0-9_])"
)
INTL_PHONE_RE = re.compile(
    r"(?<![A-Za-z0-9_])(?:\+\d{1,3}[\s.-]?)?(?:\(\d{3}\)[\s.-]?|\d{3}[\s.-])\d{3}[\s.-]\d{4}(?![A-Za-z0-9_])"
)

# Contextual name patterns (e.g., "My name is Raj Kumar", "I am Priya Sharma", "Name: John Doe")
NAME_CONTEXT_RE = re.compile(
    r"\b(my\s+name\s+is|i\s+am|i'm|call\s+me|name\s*:)\s+([A-Z][a-z]{1,24}(?:\s+[A-Z][a-z]{1,24}){0,2})",
    re.IGNORECASE,
)

# Contextual address patterns (e.g., "my address is 12 MG Road Cuttack", "living at 45 Park St, Kolkata")
ADDRESS_CONTEXT_RE = re.compile(
    r"\b(my\s+address\s+is|address\s*:|living\s+at|residing\s+at|located\s+at|ship\s+to)\s+"
    r"([A-Za-z0-9][A-Za-z0-9\s,./#-]{4,80}?)(?=(?:\s+(?:and|my|phone|email|call|please)\b|[.!?\n]|$))",
    re.IGNORECASE,
)

# Standalone street-address pattern (number + street name + Road/St/Ave/etc. + optional city/pin)
STREET_ADDRESS_RE = re.compile(
    r"\b\d{1,5}[A-Za-z]?\s+(?:[A-Z0-9][A-Za-z0-9.-]*\s+){1,4}"
    r"(?:Road|Rd|Street|St|Avenue|Ave|Lane|Ln|Marg|Nagar|Colony|Sector|Block|Boulevard|Blvd|Drive|Dr)\b"
    r"(?:[,\s]+[A-Z][A-Za-z]+(?:\s+\d{5,6})?)?"
)

PRODUCT_ALLOWLIST = {
    "slack", "trello", "zoom", "jira", "okta", "google", "safari", "android",
    "ios", "chrome", "excel", "linear", "github", "notion", "stripe", "salesforce",
    "zendesk", "intercom", "teams", "asana", "figma", "canva", "prism", "prismpm",
}


def _replace_name_match(match: re.Match) -> str:
    prefix = match.group(1)
    candidate = match.group(2).strip()
    tokens = [t.lower() for t in candidate.split()]
    if any(t in PRODUCT_ALLOWLIST for t in tokens):
        return match.group(0)
    # Require at least one capitalized word in the original text for standalone "i am / i'm"
    if prefix.lower() in ("i am", "i'm") and not any(w[0].isupper() for w in candidate.split()):
        return match.group(0)
    return f"{prefix} [NAME_REDACTED]"


def redact_pii(text: str) -> Tuple[str, bool]:
    """Redact emails, IDs, Indian/international phones, names, and addresses."""
    if not text:
        return text, False

    original = text
    text = EMAIL_RE.sub("[EMAIL_REDACTED]", text)
    text = SSN_OR_CARD_RE.sub("[ID_REDACTED]", text)
    text = IP_RE.sub("[IP_REDACTED]", text)
    text = INDIAN_PHONE_RE.sub("[PHONE_REDACTED]", text)
    text = INTL_PHONE_RE.sub("[PHONE_REDACTED]", text)
    text = NAME_CONTEXT_RE.sub(_replace_name_match, text)
    text = ADDRESS_CONTEXT_RE.sub(lambda m: f"{m.group(1)} [ADDRESS_REDACTED]", text)
    text = STREET_ADDRESS_RE.sub("[ADDRESS_REDACTED]", text)

    return text, (text != original)
