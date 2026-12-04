import hashlib
import re
import time
from collections import defaultdict, deque
from threading import Lock

# Control characters except newline/tab
_CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

# PII minimization patterns for stored transcripts / metadata
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}(?!\d)")


def sanitize_text(text: str) -> str:
    """Strip unsafe control characters and normalize whitespace without altering semantics."""
    cleaned = _CONTROL_CHAR_RE.sub("", text)
    return cleaned.strip()


def anonymize_customer_id(customer_id: str | None) -> str:
    """Hash raw customer identifiers to avoid storing unnecessary sensitive PII."""
    if not customer_id or not customer_id.strip():
        return "anon_unknown"
    cleaned = customer_id.strip()
    if cleaned.startswith("anon_"):
        return cleaned[:64]
    digest = hashlib.sha256(cleaned.encode("utf-8")).hexdigest()[:16]
    return f"anon_{digest}"


def minimize_pii_in_metadata(metadata: dict | None) -> dict:
    """Remove or mask obvious PII keys/values from arbitrary call metadata."""
    if not metadata:
        return {}
    sensitive_keys = {
        "ssn", "pan", "aadhaar", "credit_card", "card_number",
        "cvv", "pin", "password", "secret", "email", "phone", "mobile",
        "customer_name", "full_name", "address", "dob",
    }
    sanitized: dict = {}
    for k, v in metadata.items():
        key_lower = str(k).lower()
        if key_lower in sensitive_keys:
            sanitized[k] = "[MINIMIZED]"
        elif isinstance(v, str):
            val = _EMAIL_RE.sub("[EMAIL]", v)
            val = _PHONE_RE.sub("[PHONE]", val)
            sanitized[k] = sanitize_text(val)[:500]
        elif isinstance(v, (int, float, bool)):
            sanitized[k] = v
        elif isinstance(v, dict):
            sanitized[k] = minimize_pii_in_metadata(v)
        else:
            sanitized[k] = str(v)[:200]
    return sanitized


class InMemoryRateLimiter:
    """Thread-safe sliding-window rate limiter per client key."""

    def __init__(self, max_requests: int = 600, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            q = self._buckets[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= self.max_requests:
                return False
            q.append(now)
            return True
