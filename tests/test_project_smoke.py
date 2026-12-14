"""Automated smoke tests for dummy data, input validation, 429 retry, and timeout."""

from __future__ import annotations

import io
import json
from pathlib import Path
import unittest
import urllib.error

from src.app import run_pipeline
from src.resilience import execute_with_retry, validate_payload

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class TestProjectSmoke(unittest.TestCase):
    def test_dummy_data_pipeline_succeeds(self) -> None:
        sample = json.loads((PROJECT_ROOT / "dummy_data" / "sample_input.json").read_text(encoding="utf-8"))
        result = run_pipeline(sample)
        self.assertEqual(result["status"], "processed")
        self.assertEqual(result["record_id"], sample["record_id"])
        self.assertEqual(result["audit"]["audit_status"], "APPROVED")

    def test_invalid_payload_rejected(self) -> None:
        with self.assertRaises(ValueError):
            validate_payload({"record_id": ""})

    def test_http_429_retries_and_recovers(self) -> None:
        attempts = {"count": 0}

        def flaky_call() -> str:
            attempts["count"] += 1
            if attempts["count"] < 3:
                raise urllib.error.HTTPError(
                    url="https://api.example.com/v1/items",
                    code=429,
                    msg="Too Many Requests",
                    hdrs={"Retry-After": "0.001"},
                    fp=io.BytesIO(b""),
                )
            return "ok"

        result = execute_with_retry(flaky_call, max_retries=3, backoff_seconds=0.001)
        self.assertEqual(result, "ok")
        self.assertEqual(attempts["count"], 3)

    def test_timeout_exhausts_retries(self) -> None:
        def always_times_out() -> None:
            raise TimeoutError("Request timed out")

        with self.assertRaises(TimeoutError):
            execute_with_retry(always_times_out, max_retries=2, backoff_seconds=0.001)


if __name__ == "__main__":
    unittest.main()
