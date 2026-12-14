"""Domain tests for pdf-invoice-extractor: parsing, Decimal math audit, idempotency, CSV export, and CLI."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from src.app import process_batch_dir, run_pipeline
from src.extractor import export_erp_csv, parse_invoice_text, validate_invoice_math
from src.resilience import IdempotencyStore

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DUMMY_DIR = PROJECT_ROOT / "dummy_data"


class TestInvoiceExtractor(unittest.TestCase):
    def test_valid_invoice_text_parses_and_approves(self) -> None:
        raw_text = (DUMMY_DIR / "sample_invoice_text.txt").read_text(encoding="utf-8")
        parsed = parse_invoice_text(raw_text)
        audit = validate_invoice_math(parsed)

        self.assertEqual(audit["invoice_number"], "INV-2026-0419")
        self.assertEqual(audit["vendor"], "Northwind Logistics Example Ltd.")
        self.assertEqual(audit["computed_subtotal"], "1480.50")
        self.assertEqual(audit["computed_tax"], "148.05")
        self.assertEqual(audit["computed_total"], "1628.55")
        self.assertEqual(audit["variance"], "0.00")
        self.assertTrue(audit["math_valid"])
        self.assertEqual(audit["audit_status"], "APPROVED")

    def test_discrepancy_invoice_flagged_with_exact_variance(self) -> None:
        raw_text = (DUMMY_DIR / "sample_invoice_discrepancy.txt").read_text(encoding="utf-8")
        result = run_pipeline(raw_text)

        self.assertEqual(result["status"], "quarantined_for_review")
        self.assertFalse(result["audit"]["math_valid"])
        self.assertEqual(result["audit"]["audit_status"], "FLAGGED_DISCREPANCY")
        self.assertEqual(result["audit"]["computed_total"], "1045.00")
        self.assertEqual(result["audit"]["stated_total"], "1195.00")
        self.assertEqual(result["audit"]["variance"], "150.00")

    def test_duplicate_invoice_skipped_by_idempotency_store(self) -> None:
        raw_text = (DUMMY_DIR / "sample_invoice_text.txt").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp_dir:
            store = IdempotencyStore(Path(tmp_dir) / "idem.json")
            first = run_pipeline(raw_text, idempotency_store=store)
            second = run_pipeline(raw_text, idempotency_store=store)

            self.assertEqual(first["status"], "processed")
            self.assertEqual(second["status"], "skipped_duplicate")
            self.assertEqual(first["idempotency_key"], second["idempotency_key"])

    def test_batch_processing_and_csv_export(self) -> None:
        records = process_batch_dir(DUMMY_DIR)
        # sample_input.json + sample_invoice_discrepancy.txt + sample_invoice_text.txt (same invoice# -> duplicate)
        self.assertEqual(len(records), 3)
        statuses = [r["status"] for r in records]
        self.assertIn("processed", statuses)
        self.assertIn("quarantined_for_review", statuses)
        self.assertIn("skipped_duplicate", statuses)

        with tempfile.TemporaryDirectory() as tmp_dir:
            csv_path = export_erp_csv(records, Path(tmp_dir) / "erp_export.csv")
            with csv_path.open("r", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len(rows), 3)
            self.assertEqual(rows[0]["invoice_number"], "INV-2026-0419")

    def test_cli_runs_and_outputs_valid_json(self) -> None:
        proc = subprocess.run(
            [sys.executable, "-m", "src.app", "--batch-dir", str(DUMMY_DIR)],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["processed_count"], 3)
        self.assertEqual(data["approved_count"], 1)
        self.assertEqual(data["discrepancy_count"], 1)
        self.assertEqual(data["duplicate_count"], 1)


if __name__ == "__main__":
    unittest.main()
