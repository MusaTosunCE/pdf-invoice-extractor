"""Deterministic invoice text parser, Decimal financial auditor, and ERP CSV exporter."""

from __future__ import annotations

import csv
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
import re
from typing import Any

_CENT = Decimal("0.01")

_HEADER_PATTERNS = {
    "vendor": re.compile(r"^Vendor\s*:\s*(.+)$", re.IGNORECASE | re.MULTILINE),
    "source_email": re.compile(r"^Vendor\s*Email\s*:\s*(.+)$", re.IGNORECASE | re.MULTILINE),
    "invoice_number": re.compile(r"^Invoice\s*(?:Number|#)\s*:\s*(.+)$", re.IGNORECASE | re.MULTILINE),
    "po_number": re.compile(r"^PO\s*(?:Number|#)\s*:\s*(.+)$", re.IGNORECASE | re.MULTILINE),
    "issue_date": re.compile(r"^Issue\s*Date\s*:\s*(.+)$", re.IGNORECASE | re.MULTILINE),
    "due_date": re.compile(r"^Due\s*Date\s*:\s*(.+)$", re.IGNORECASE | re.MULTILINE),
    "currency": re.compile(r"^Currency\s*:\s*(.+)$", re.IGNORECASE | re.MULTILINE),
}

_LINE_ITEM_RE = re.compile(
    r"SKU\s*:\s*(?P<sku>[^|]+?)\s*\|\s*"
    r"Description\s*:\s*(?P<description>[^|]+?)\s*\|\s*"
    r"Qty\s*:\s*(?P<qty>[0-9]+(?:\.[0-9]+)?)\s*\|\s*"
    r"Unit\s*Price\s*:\s*\$?(?P<unit_price>[0-9,]+(?:\.[0-9]+)?)"
    r"(?:\s*\|\s*Line\s*Total\s*:\s*\$?(?P<line_total>[0-9,]+(?:\.[0-9]+)?))?",
    re.IGNORECASE,
)
_TAX_RATE_RE = re.compile(r"^Tax\s*Rate\s*:\s*([0-9]+(?:\.[0-9]+)?)\s*(%?)$", re.IGNORECASE | re.MULTILINE)
_TOTAL_DUE_RE = re.compile(
    r"^(?:Total\s*Due|Total|Amount\s*Due)\s*:\s*\$?([0-9,]+(?:\.[0-9]+)?)$",
    re.IGNORECASE | re.MULTILINE,
)


def to_decimal(value: Any, default: str = "0.00") -> Decimal:
    """Safely convert numeric or formatted currency strings to quantized Decimal."""
    if isinstance(value, Decimal):
        return value.quantize(_CENT, rounding=ROUND_HALF_UP)
    cleaned = str(value if value is not None else default).replace("$", "").replace(",", "").strip()
    try:
        return Decimal(cleaned).quantize(_CENT, rounding=ROUND_HALF_UP)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid decimal amount: {value!r}") from exc


def parse_invoice_text(raw_text: str) -> dict[str, Any]:
    """Parse OCR/extracted plain-text invoice content into a structured dictionary."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        raise ValueError("Invoice text must be a non-empty string.")

    parsed: dict[str, Any] = {
        "action": "extract_invoice",
        "currency": "USD",
        "tax_rate": "0.00",
        "line_items": [],
    }
    for key, pattern in _HEADER_PATTERNS.items():
        match = pattern.search(raw_text)
        if match:
            parsed[key] = match.group(1).strip()

    inv_num = str(parsed.get("invoice_number") or "UNKNOWN")
    parsed["record_id"] = f"inv-{inv_num.lower()}"
    parsed.setdefault("source_email", "ap-demo@example.com")

    tax_match = _TAX_RATE_RE.search(raw_text)
    if tax_match:
        raw_rate = Decimal(tax_match.group(1))
        if tax_match.group(2) == "%" or raw_rate > Decimal("1"):
            raw_rate = raw_rate / Decimal("100")
        parsed["tax_rate"] = str(raw_rate)

    total_match = _TOTAL_DUE_RE.search(raw_text)
    if total_match:
        parsed["total_usd"] = str(to_decimal(total_match.group(1)))

    items: list[dict[str, Any]] = []
    for match in _LINE_ITEM_RE.finditer(raw_text):
        item = {
            "sku": match.group("sku").strip(),
            "description": match.group("description").strip(),
            "qty": Decimal(match.group("qty").strip()),
            "unit_price": str(to_decimal(match.group("unit_price"))),
        }
        if match.group("line_total"):
            item["stated_line_total"] = str(to_decimal(match.group("line_total")))
        items.append(item)

    if not items:
        raise ValueError("No valid invoice line items found in text.")
    parsed["line_items"] = items
    return parsed


def validate_invoice_math(invoice: dict[str, Any]) -> dict[str, Any]:
    """Verify invoice subtotal, tax, and grand total with exact Decimal arithmetic."""
    line_items = invoice.get("line_items") or []
    if not isinstance(line_items, list) or not line_items:
        raise ValueError("Invoice must include at least one line item.")

    computed_subtotal = Decimal("0.00")
    normalized_items: list[dict[str, Any]] = []
    for raw_item in line_items:
        qty = Decimal(str(raw_item.get("qty", 0)))
        unit_price = to_decimal(raw_item.get("unit_price", "0.00"))
        if qty <= 0 or unit_price < Decimal("0.00"):
            raise ValueError(f"Invalid line item quantity/price in {raw_item!r}")
        line_total = (qty * unit_price).quantize(_CENT, rounding=ROUND_HALF_UP)
        computed_subtotal += line_total
        normalized_items.append(
            {
                "sku": str(raw_item.get("sku") or "N/A"),
                "description": str(raw_item.get("description") or ""),
                "qty": float(qty) if qty % 1 else int(qty),
                "unit_price": str(unit_price),
                "line_total": str(line_total),
            }
        )

    raw_tax_rate = Decimal(str(invoice.get("tax_rate", "0")))
    if raw_tax_rate > Decimal("1"):
        raw_tax_rate = raw_tax_rate / Decimal("100")

    computed_tax = (computed_subtotal * raw_tax_rate).quantize(_CENT, rounding=ROUND_HALF_UP)
    computed_total = (computed_subtotal + computed_tax).quantize(_CENT, rounding=ROUND_HALF_UP)

    stated_raw = invoice.get("total_usd", computed_total)
    stated_total = to_decimal(stated_raw)
    variance = (stated_total - computed_total).quantize(_CENT, rounding=ROUND_HALF_UP)
    math_valid = variance == Decimal("0.00")

    return {
        "invoice_number": str(invoice.get("invoice_number") or invoice.get("record_id") or "UNKNOWN"),
        "vendor": str(invoice.get("vendor") or "Unknown Vendor"),
        "po_number": str(invoice.get("po_number") or ""),
        "currency": str(invoice.get("currency") or "USD"),
        "line_item_count": len(normalized_items),
        "line_items": normalized_items,
        "computed_subtotal": str(computed_subtotal),
        "computed_tax": str(computed_tax),
        "computed_total": str(computed_total),
        "stated_total": str(stated_total),
        "variance": str(variance),
        "math_valid": math_valid,
        "audit_status": "APPROVED" if math_valid else "FLAGGED_DISCREPANCY",
    }


def export_erp_csv(records: list[dict[str, Any]], output_path: str | Path) -> Path:
    """Export audited invoice records to an ERP-ready CSV file."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "record_id",
        "invoice_number",
        "vendor",
        "po_number",
        "currency",
        "computed_subtotal",
        "computed_tax",
        "computed_total",
        "stated_total",
        "variance",
        "audit_status",
        "status",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for rec in records:
            audit = rec.get("audit") or {}
            writer.writerow(
                {
                    "record_id": rec.get("record_id", ""),
                    "invoice_number": audit.get("invoice_number", ""),
                    "vendor": audit.get("vendor", ""),
                    "po_number": audit.get("po_number", ""),
                    "currency": audit.get("currency", ""),
                    "computed_subtotal": audit.get("computed_subtotal", ""),
                    "computed_tax": audit.get("computed_tax", ""),
                    "computed_total": audit.get("computed_total", ""),
                    "stated_total": audit.get("stated_total", ""),
                    "variance": audit.get("variance", ""),
                    "audit_status": audit.get("audit_status", ""),
                    "status": rec.get("status", ""),
                }
            )
    return path
