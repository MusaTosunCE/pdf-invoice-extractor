"""Starter automation entrypoint for pdf-invoice-extractor (stack: python)."""

from __future__ import annotations

import os
from typing import Any, Callable

from .resilience import execute_with_retry, validate_payload

STACK_NAME = 'python'


def _default_worker(validated: dict[str, Any]) -> dict[str, Any]:
    return {
        "status": "processed",
        "project": 'pdf-invoice-extractor',
        "stack": STACK_NAME,
        "record_id": validated["record_id"],
    }


def run_pipeline(
    payload: dict[str, Any],
    worker: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Validate input payload and run processing with 429/timeout retry protection."""
    validated = validate_payload(payload)
    max_retries = int(os.getenv("MAX_RETRIES", "3"))
    backoff = float(os.getenv("RETRY_BACKOFF_SECONDS", "0.05"))
    timeout = float(os.getenv("REQUEST_TIMEOUT_SECONDS", "15"))

    fn = worker if worker is not None else _default_worker
    return execute_with_retry(
        lambda: fn(validated),
        max_retries=max_retries,
        backoff_seconds=backoff,
        timeout_seconds=timeout,
    )
