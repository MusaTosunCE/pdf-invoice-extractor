"""Input validation, timeout guards, and HTTP 429 retry helpers."""

from __future__ import annotations

import time
from typing import Any, Callable
import urllib.error


class RateLimitError(RuntimeError):
    """Raised when an upstream API responds with HTTP 429 Too Many Requests."""


def validate_payload(
    payload: dict[str, Any],
    required_fields: tuple[str, ...] = ("record_id", "source_email", "action"),
) -> dict[str, Any]:
    """Validate incoming dictionary payload and required non-empty fields."""
    if not isinstance(payload, dict):
        raise ValueError("Payload must be a JSON object/dictionary.")

    missing = [
        field
        for field in required_fields
        if field not in payload or payload[field] is None or str(payload[field]).strip() == ""
    ]
    if missing:
        raise ValueError(f"Missing or empty required fields: {', '.join(missing)}")
    return payload


def execute_with_retry(
    func: Callable[[], Any],
    *,
    max_retries: int = 3,
    backoff_seconds: float = 0.05,
    timeout_seconds: float = 15.0,
) -> Any:
    """Execute a callable with exponential backoff on HTTP 429 and TimeoutError."""
    if timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be positive.")
    if max_retries < 0:
        raise ValueError("max_retries cannot be negative.")

    attempt = 0
    while True:
        try:
            return func()
        except urllib.error.HTTPError as exc:
            if exc.code != 429 or attempt >= max_retries:
                raise
        except (RateLimitError, TimeoutError):
            if attempt >= max_retries:
                raise

        delay = backoff_seconds * (2 ** attempt)
        if delay > 0:
            time.sleep(delay)
        attempt += 1
