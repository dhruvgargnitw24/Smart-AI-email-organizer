import html
import re

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
_EMAIL_RE = re.compile(r"\b[\w\.-]+@[\w\.-]+\.\w+\b")
_NON_ALPHA_RE = re.compile(r"[^a-z0-9\s\.\,\!\?']")
_WHITESPACE_RE = re.compile(r"\s+")


def clean_email_text(text: str) -> str:
    """Normalize raw email text for GloVe tokenization and LSTM classification."""
    if not text:
        return ""
    cleaned = html.unescape(text)
    cleaned = _HTML_TAG_RE.sub(" ", cleaned)
    cleaned = _URL_RE.sub(" url ", cleaned)
    cleaned = _EMAIL_RE.sub(" email ", cleaned)
    cleaned = cleaned.lower()
    cleaned = _NON_ALPHA_RE.sub(" ", cleaned)
    cleaned = _WHITESPACE_RE.sub(" ", cleaned).strip()
    return cleaned


def combine_subject_and_body(subject: str, body: str) -> str:
    """Combine and clean email subject and body into a single input string."""
    subj = clean_email_text(subject or "")
    content = clean_email_text(body or "")
    if subj and content:
        return f"{subj} {content}"
    return subj or content
