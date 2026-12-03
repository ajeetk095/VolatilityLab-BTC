"""Input validation and abuse-protection helpers (pure Python, no Streamlit dependency)."""
from __future__ import annotations

import html
import re
import threading
import time
from collections import deque

_EMAIL_RE = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$")
_EMAIL_FIND_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_HEADER_BREAK_RE = re.compile(r"[\r\n]+")


def escape(text: object) -> str:
    """HTML-escape any value before it is placed inside unsafe_allow_html markup."""
    return html.escape(str(text), quote=True)


def clean_text(text: str, max_len: int) -> str:
    """Strip control characters and trim. Newlines are kept; use clean_header for single-line fields."""
    text = _CONTROL_RE.sub("", str(text or "")).strip()
    return text[:max_len]


def clean_header(text: str, max_len: int) -> str:
    """Single-line value safe for an e-mail header (blocks header injection)."""
    return _HEADER_BREAK_RE.sub(" ", clean_text(text, max_len)).strip()


def is_valid_email(address: str) -> bool:
    address = (address or "").strip()
    return 3 < len(address) <= 254 and bool(_EMAIL_RE.match(address)) and ".." not in address


def redact_emails(text: str) -> str:
    """Hide e-mail addresses in text that is previewed publicly (e.g. teammates' details in a report)."""
    return _EMAIL_FIND_RE.sub("[email hidden]", text)


class RateLimiter:
    """Sliding-window limiter. Thread-safe; share one instance with st.cache_resource for a global cap."""

    def __init__(self, max_events: int, window_seconds: float):
        self.max_events = max_events
        self.window = window_seconds
        self._events: deque[float] = deque()
        self._lock = threading.Lock()

    def allow(self, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        with self._lock:
            while self._events and now - self._events[0] > self.window:
                self._events.popleft()
            if len(self._events) >= self.max_events:
                return False
            self._events.append(now)
            return True

    def retry_after(self, now: float | None = None) -> float:
        now = time.monotonic() if now is None else now
        with self._lock:
            if not self._events or len(self._events) < self.max_events:
                return 0.0
            return max(0.0, self.window - (now - self._events[0]))
