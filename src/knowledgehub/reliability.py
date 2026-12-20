"""Small, bounded retry policy for remote Gemini calls."""
from __future__ import annotations

import random
import time

MAX_RETRIES = 2
TIMEOUT_SECONDS = 20


def is_transient(exc: Exception) -> bool:
    """Classify known temporary failures; never retry unknown or business errors."""
    if isinstance(exc, (TimeoutError, ConnectionError)):
        return True
    try:
        from google.api_core import exceptions as google_errors
        if isinstance(exc, (google_errors.DeadlineExceeded,
                            google_errors.ServiceUnavailable,
                            google_errors.ResourceExhausted,
                            google_errors.TooManyRequests,
                            google_errors.InternalServerError)):
            return True
    except ImportError:
        pass
    status = getattr(exc, 'status_code', None)
    if status is None:
        response = getattr(exc, 'response', None)
        status = getattr(response, 'status_code', None)
    return status in (408, 429, 500, 502, 503, 504)


def retry_transient(operation, *, sleep=time.sleep):
    """One initial call plus at most two retries, with bounded backoff."""
    for attempt in range(MAX_RETRIES + 1):
        try:
            return operation()
        except Exception as exc:
            if attempt == MAX_RETRIES or not is_transient(exc):
                raise
            sleep(min(0.5 * (2 ** attempt), 1.0) + random.uniform(0, 0.1))
