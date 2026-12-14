# pdf-invoice-extractor

B2B Supplier Invoice Extraction, `Decimal` Financial Audit & Idempotent ERP Export Pipeline (`python`).

## What Problem It Solves
Manual accounts-payable invoice entry causes silent rounding drift, missed tax mismatches, and duplicate ERP postings. This pipeline parses structured JSON or extracted OCR invoice text, verifies subtotal + tax + grand total using exact Python `Decimal` arithmetic, flags discrepancies for human review, prevents duplicate ingestion via SHA-256 idempotency keys, and exports clean ERP-ready CSV/JSON records.

## Architecture

```text
  [ Invoice JSON / Extracted OCR Text ]
                   │
                   ▼
         [ src/extractor.py ]
     Parse headers & line items
     Exact Decimal math & tax audit
                   │
        ┌──────────┴──────────┐
        ▼                     ▼
  math_valid=True      math_valid=False
   (APPROVED)       (FLAGGED_DISCREPANCY)
        │                     │
        ▼                     ▼
[ src/resilience.py: IdempotencyStore + 429/Timeout Retry ]
        │
        ▼
[ ERP JSON Response / CSV Export ]
```

## Project Structure
- `src/extractor.py` — Plain-text invoice parser (`parse_invoice_text`), exact `Decimal` auditor (`validate_invoice_math`), and CSV exporter (`export_erp_csv`).
- `src/resilience.py` — Required-field schema validation, SHA-256 `IdempotencyStore`, and `Retry-After`-aware HTTP `429`/timeout retry executor.
- `src/app.py` — Pipeline orchestrator (`run_pipeline`, `process_batch_dir`) and CLI entrypoint.
- `dummy_data/` — Synthetic RFC 2606 `@example.com` fixtures (`sample_input.json`, `sample_invoice_text.txt`, `sample_invoice_discrepancy.txt`).
- `tests/` — Automated smoke, math audit, discrepancy flagging, idempotency, CSV export, and CLI tests.
- `DELIVERY_CHECKLIST.md` — 8-point pre-delivery security & quality checklist.

## Setup & Usage

```powershell
# 1. Copy environment template (never commit real secrets)
Copy-Item .env.example .env

# 2. Run all unit tests
py -m unittest discover -s tests -v

# 3. Run batch extraction & Decimal audit on synthetic dummy_data/
py -m src.app --batch-dir dummy_data

# 4. Optional: export audited records to CSV
py -m src.app --batch-dir dummy_data --export-csv out/erp_invoices.csv
```

## Sample Input & Output

**Sample Input (`dummy_data/sample_invoice_discrepancy.txt`):**
- Line items: `2 x 400.00 + 3 x 50.00 = 950.00`, Tax `10%` (`95.00`), Computed Total `1045.00`, Stated Total `1195.00`.

**CLI Output (`py -m src.app --batch-dir dummy_data`):**
```json
{
  "processed_count": 3,
  "approved_count": 1,
  "discrepancy_count": 1,
  "duplicate_count": 1
}
```
- `INV-2026-0419` (`sample_input.json`) → `status: "processed"`, `audit_status: "APPROVED"`, `variance: "0.00"`.
- `INV-2026-0991` (`sample_invoice_discrepancy.txt`) → `status: "quarantined_for_review"`, `audit_status: "FLAGGED_DISCREPANCY"`, `variance: "150.00"`.
- Duplicate `INV-2026-0419` (`sample_invoice_text.txt`) → `status: "skipped_duplicate"` via `IdempotencyStore`.

## Security & Privacy Notes
- Zero hardcoded credentials or live API keys; all examples use `@example.com` dummy entities.
- Financial calculations strictly use `decimal.Decimal` (`ROUND_HALF_UP`).
