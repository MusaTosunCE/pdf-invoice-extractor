# pdf-invoice-extractor

B2B PDF Invoice OCR, Line-Item Extraction & ERP Validation Pipeline (`python`).

## Portfolio Highlights
- **Problem Solved:** Eliminates manual invoice entry by extracting header totals and line items from supplier PDFs with strict schema checks.
- **Reliability & Error Handling:** Built-in payload validation (`src/resilience.py`), HTTP `429` exponential backoff retries, timeout protection, and synthetic `dummy_data/` test isolation.
- **Privacy Guarantee:** Zero real client invoices or live API keys; all examples use RFC 2606 `@example.com` dummy records.

## Project Structure
- `src/app.py`: Invoice extraction pipeline entrypoint (`run_pipeline`).
- `src/resilience.py`: Input validation, `429` retry/backoff, and timeout guards.
- `dummy_data/sample_input.json`: Synthetic B2B invoice payload.
- `tests/test_project_smoke.py`: Automated smoke, validation, retry, and timeout tests.
- `DELIVERY_CHECKLIST.md`: 8-point pre-delivery security & quality checklist.

## Quickstart & Verification
```powershell
Copy-Item .env.example .env
py -m unittest discover -s tests -v
```
