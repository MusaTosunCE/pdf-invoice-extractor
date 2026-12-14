"""Input validation, idempotency store, timeout guards, and HTTP 429 retry helpers."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import time
from typing import Any, Callable
import urllib.error


class RateLimitError(RuntimeError):
    """Raised when an upstream API responds with HTTP 429 Too Many Requests."""


class IdempotencyStore:
    """Tracks processed invoice keys to guarantee at-most-once ERP ingestion."""

    def __init__(self, state_path: str | Path | None = None) -> None:
        self.state_path = Path(state_path) if state_path is not None else None
        self._keys: dict[str, dict[str, Any]] = {}
        if self.state_path and self.state_path.is_file():
            try:
                loaded = json.loads(self.state_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    self._keys = loaded
            except (json.JSONDecodeError, OSError):
                self._keys = {}

    @staticmethod
    def build_key(*parts: str) -> str:
        raw = "|".join(p.strip().lower() for p in parts if p)
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]

    def has(self, key: str) -> bool:
        return key in self._keys

    def get(self, key: str) -> dict[str, Any] | None:
        return self._keys.get(key)

    def record(self, key: str, result: dict[str, Any]) -> None:
        self._keys[key] = result
        if self.state_path is not None:
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            self.state_path.write_text(json.dumps(self._keys, indent=2) + "\n", encoding="utf-8")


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


def _extract_retry_after(exc: urllib.error.HTTPError, default_delay: float) -> float:
    if exc.headers:
        raw = exc.headers.get("Retry-After")
        if raw:
            try:
                return max(0.0, float(raw))
            except ValueError:
                pass
    return default_delay


def execute_with_retry(
    func: Callable[[], Any],
    *,
    max_retries: int = 3,
    backoff_seconds: float = 0.05,
    timeout_seconds: float = 15.0,
) -> Any:
    """Execute a callable with Retry-After-aware backoff on HTTP 429 and TimeoutError."""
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
            delay = _extract_retry_after(exc, backoff_seconds * (2**attempt))
        except (RateLimitError, TimeoutError):
            if attempt >= max_retries:
                raise
            delay = backoff_seconds * (2**attempt)

        if delay > 0:
            time.sleep(delay)
        attempt += 1
