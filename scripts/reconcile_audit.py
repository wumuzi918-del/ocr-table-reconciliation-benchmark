#!/usr/bin/env python3
"""
Deterministic OCR Table Reconciliation & Variance Audit Harness.
Zero external dependencies (Python 3.8+ standard library only).

Validates OCR-extracted invoice, receipt, and supplier statement CSV rows by:
1. Stripping repeated multi-page headers embedded inside tabular exports.
2. Normalizing currency symbols, thousands separators, European comma decimals,
   and Unicode non-breaking spaces (U+00A0).
3. Verifying leading-zero SKU/account preservation.
4. Checking row-level arithmetic: ABS(ROUND(qty * unit_price, 2) - line_total) <= tolerance.
5. Emitting a clean reconciled CSV plus a JSON summary of PASS vs CHECK_OCR exceptions.
"""
import argparse
import csv
import json
import os
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def parse_decimal(raw: str):
    if raw is None:
        return None
    s = str(raw).replace("\u00a0", "").replace(" ", "").strip()
    if not s:
        return None
    # Handle accounting negative parentheses e.g. ($12.50) -> -12.50
    neg = False
    if s.startswith("(") and s.endswith(")"):
        neg = True
        s = s[1:-1].strip()
    s = re.sub(r"[$€£¥]", "", s)
    # Detect European format (e.g. 1.234,56 -> 1234.56) vs US format (1,234.56 -> 1234.56)
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        parts = s.split(",")
        if len(parts) == 2 and len(parts[1]) in (1, 2):
            s = s.replace(",", ".")
        else:
            s = s.replace(",", "")
    try:
        val = Decimal(s)
        return -val if neg else val
    except InvalidOperation:
        return None


def round2(d: Decimal) -> Decimal:
    return d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def audit_csv(input_path: str, output_csv: str, tolerance: Decimal = Decimal("0.01")) -> dict:
    with open(input_path, "r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    cleaned = []
    skipped_repeated_headers = 0
    pass_count = 0
    flag_count = 0
    total_extracted = Decimal("0.00")
    total_computed = Decimal("0.00")
    flagged_cases = []

    for idx, r in enumerate(rows, start=2):
        doc_id = (r.get("doc_id") or "").strip()
        sku = (r.get("sku") or "").strip()
        desc = (r.get("description") or "").replace("\u00a0", " ").strip()
        # Filter out repeated multi-page header rows
        if doc_id.lower() in ("doc_id", "invoice_id") or (r.get("qty") or "").strip().lower() == "qty":
            skipped_repeated_headers += 1
            continue

        qty = parse_decimal(r.get("qty"))
        unit_price = parse_decimal(r.get("unit_price"))
        line_total = parse_decimal(r.get("extracted_total"))
        issues = []

        if qty is None:
            issues.append("NON_NUMERIC_QTY")
        if unit_price is None:
            issues.append("NON_NUMERIC_UNIT_PRICE")
        if line_total is None:
            issues.append("NON_NUMERIC_TOTAL")
        if sku and not re.match(r"^[A-Za-z0-9-]+$", sku):
            issues.append("MALFORMED_SKU")

        computed = None
        variance = None
        if qty is not None and unit_price is not None and line_total is not None:
            computed = round2(qty * unit_price)
            variance = round2(computed - line_total)
            total_extracted += line_total
            total_computed += computed
            if abs(variance) > tolerance:
                issues.append(f"VARIANCE_{variance}")

        status = "PASS" if not issues else "CHECK_OCR"
        if status == "PASS":
            pass_count += 1
        else:
            flag_count += 1
            flagged_cases.append({
                "csv_line": idx,
                "doc_id": doc_id,
                "sku": sku,
                "raw_qty": r.get("qty"),
                "raw_unit_price": r.get("unit_price"),
                "raw_total": r.get("extracted_total"),
                "issues": issues,
            })

        cleaned.append({
            "doc_id": doc_id,
            "scenario": (r.get("scenario") or "").strip(),
            "sku": sku,
            "description": desc,
            "qty": str(qty) if qty is not None else "",
            "unit_price": str(unit_price) if unit_price is not None else "",
            "extracted_total": str(line_total) if line_total is not None else "",
            "computed_total": str(computed) if computed is not None else "",
            "variance": str(variance) if variance is not None else "",
            "audit_status": status,
            "issues": ";".join(issues),
        })

    if output_csv:
        os.makedirs(os.path.dirname(os.path.abspath(output_csv)), exist_ok=True)
        with open(output_csv, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(cleaned[0].keys()) if cleaned else ["audit_status"])
            w.writeheader()
            w.writerows(cleaned)

    return {
        "input_file": input_path,
        "rows_evaluated": len(cleaned),
        "repeated_headers_removed": skipped_repeated_headers,
        "pass_rows": pass_count,
        "flagged_rows": flag_count,
        "pass_rate_pct": round((pass_count / len(cleaned) * 100.0), 2) if cleaned else 0.0,
        "sum_extracted": str(round2(total_extracted)),
        "sum_computed": str(round2(total_computed)),
        "net_footer_variance": str(round2(total_computed - total_extracted)),
        "flagged_cases": flagged_cases,
    }


def main():
    ap = argparse.ArgumentParser(description="Audit OCR-extracted tabular CSV rows for arithmetic and formatting anomalies.")
    ap.add_argument("--input", default="datasets/benchmark_ocr_noisy.csv", help="Path to OCR-extracted CSV file")
    ap.add_argument("--output", default="datasets/reconciled_output.csv", help="Path to write normalized audit CSV")
    ap.add_argument("--tolerance", default="0.01", help="Allowed rounding variance (default 0.01)")
    args = ap.parse_args()

    report = audit_csv(args.input, args.output, Decimal(args.tolerance))
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
