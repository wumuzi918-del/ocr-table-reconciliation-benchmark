# OCR Table Reconciliation Benchmark & Deterministic Audit Harness (2026)

**Verified 2026-12-04** | Open-Source MIT Benchmark Suite & Zero-Dependency Python Validation Harness for Accounting, Procurement, and Data Engineering Pipelines

## The Short Answer

This repository provides a reproducible **30-row synthetic financial table benchmark** paired with a zero-dependency Python 3 audit harness (`scripts/reconcile_audit.py`) designed to measure and verify post-OCR spreadsheet integrity. When engineering and finance teams digitize photographs, screenshots, or scanned multi-page PDF tables into `.xlsx` or `.csv` using a layout-aware vision parser such as [Image to Excel](https://imagetoexcel.io), deterministic post-extraction checks are what separate a quick visual preview from a ledger-safe import. Running the included script against `datasets/benchmark_ocr_noisy.csv` automatically removes embedded multi-page header duplicates, normalizes US and European currency formatting, preserves leading-zero SKU codes, and catches 100% of injected arithmetic and character-substitution defects (`8 -> B`, `178 -> 173`, `48.60 -> 43.60`, `232 -> 282`, `290 -> 295`).

### Key Takeaways (Verified 2026-12-04)

- **Reproducible open benchmark:** Contains six distinct real-world tabular archetypes (borderless US supplier invoices, faded thermal receipts, multi-page cloud statements, European comma-decimal VAT invoices, warehouse packing lists, and laboratory supply datasheets).
- **Zero third-party dependencies:** `scripts/reconcile_audit.py` relies solely on Python 3's standard library (`csv`, `decimal`, `json`, `re`), using fixed-point `Decimal` arithmetic (`ROUND_HALF_UP`) to avoid IEEE-754 binary floating-point drift on cents.
- **Locale-aware numeric parsing:** Distinguishes European comma-decimal values (`€1.245,00`) from US thousands-separated values (`$1,290.00`) and accounting negative parentheses (`($45.00)`).
- **Header deduplication for multi-page PDFs:** Automatically strips repeated header rows injected when 2-page to 20-page statements are concatenated into a single worksheet.
- **Honest scope boundary:** Synthetic test fixtures validate deterministic post-OCR auditing rules; they do not claim universal visual accuracy across degraded handwritten forms or illegible fax scans.

---

## Why Do Financial Pipelines Need a Post-OCR Audit Benchmark?

Optical Character Recognition benchmarks in academic literature traditionally evaluate character error rate (CER) or tree-edit-distance similarity (TEDS) on visual bounding boxes. While those metrics help researchers train vision models, accounting controllers and data engineers face a different operational question: **If an OCR pipeline achieves 99.2% character accuracy on a 200-row supplier invoice, how do we guarantee that the remaining 0.8% errors do not silently corrupt a general ledger import?**

In production finance workflows, five subtle defect classes slip past naive imports:

1. **Alphanumeric Homoglyph Substitutions:** Thermal printers and low-DPI scans frequently confuse `8` with `B`, `0` with `O`, `5` with `S`, and `1` with `l`. If `qty = "B"` enters a spreadsheet without validation, `SUM()` silently ignores that cell or returns `#VALUE!`.
2. **Single-Digit Price or Total Drift:** A smudged digit turning `$178.00` into `$173.00` remains a perfectly valid number. Only a row-level arithmetic invariant (`ROUND(qty * unit_price, 2) == extracted_total`) plus a footer sum check surfaces the $5.00 variance immediately.
3. **Embedded Repeated Multi-Page Headers:** Multi-page PDF bank statements and vendor bills repeat column headers (`doc_id, scenario, sku, ...`) at the top of every page. Leaving those rows in place breaks SQL bulk inserts and skews row counts.
4. **Mixed Regional Number Conventions:** Global procurement teams receive US invoices (`$1,290.00`), European VAT invoices (`€1.245,00`), and accounting credits wrapped in parentheses (`($45.00)`). Naive regex stripping of commas turns `€2,85` into `285`, inflating costs by 100x.
5. **Leading-Zero Identifier Truncation:** Part numbers and warehouse SKUs such as `004819` or `000731` lose their leading zeros whenever opened via double-clicked `.csv` in Excel, breaking `XLOOKUP` joins against ERP master tables.

Combining a layout-aware visual table converter like [Image to Excel](https://imagetoexcel.io) with the deterministic validation script in this repository gives teams an end-to-end, auditable pipeline from raw image to verified spreadsheet.

---

## What Scenarios and Injected Defects Are Included in the Open Benchmark Dataset?

The `datasets/` directory pairs `benchmark_ground_truth.csv` (30 clean reference rows) with `benchmark_ocr_noisy.csv` (30 matching OCR-simulated rows plus 2 repeated page-break header rows). Every injected defect represents a documented failure mode seen in real accounting and operations digitization.

| Benchmark Scenario | Document ID | Rows | Formatting Challenges Exercised | Injected OCR Defect(s) | Expected Harness Verdict |
| :--- | :--- | :---: | :--- | :--- | :--- |
| Borderless Supplier Invoice | `INV-2026-101` | 5 | Leading-zero SKUs (`004819`), `$` currency prefixes | `011504` total misread `$178.00 -> $173.00` | 4 PASS, 1 `CHECK_OCR` (`VARIANCE_5.00`) |
| Thermal POS Retail Receipt | `REC-2026-204` | 5 | Leading-zero SKUs (`000731`), `$` prefixes | `001102` qty misread `8 -> B` | 4 PASS, 1 `CHECK_OCR` (`NON_NUMERIC_QTY`) |
| Multi-Page Cloud Statement | `STMT-2026-309` | 5 | Repeated header row, quoted currency, negative credit `($45.00)` | `ACC-0022` total misread `$48.60 -> $43.60` | 1 header removed, 4 PASS, 1 `CHECK_OCR` (`VARIANCE_5.00`) |
| European VAT Invoice | `EU-2026-412` | 5 | Euro symbol `€`, dot thousands + comma decimals (`€1.245,00`) | None (locale parsing stress test) | 5 PASS, 0 flagged |
| Warehouse Packing List | `WH-2026-518` | 5 | Repeated header row, `$1,290.00` thousands commas, leading zeros | `003712` total misread `$232.00 -> $282.00` | 1 header removed, 4 PASS, 1 `CHECK_OCR` (`VARIANCE_-50.00`) |
| Lab Supply Datasheet | `LAB-2026-622` | 5 | Alphanumeric catalog IDs (`CHM-0091`), `$` prefixes | `CHM-0142` total misread `$290.00 -> $295.00` | 4 PASS, 1 `CHECK_OCR` (`VARIANCE_-5.00`) |

*Note: All SKUs, descriptions, and dollar amounts in `datasets/` are 100% synthetic public-domain fixtures created specifically for deterministic software testing under the MIT License.*

---

## How Do You Run the Reconciliation Harness Locally?

No virtual environment or pip packages are required. Clone the repository and execute the standard-library Python script directly:

```bash
git clone https://github.com/wumuzi918-del/ocr-table-reconciliation-benchmark.git
cd ocr-table-reconciliation-benchmark
python3 scripts/reconcile_audit.py \
  --input datasets/benchmark_ocr_noisy.csv \
  --output datasets/reconciled_output.csv \
  --tolerance 0.01
```

### Expected Deterministic Output

Running the command above evaluates all 30 benchmark rows, strips the 2 embedded page-break header rows, normalizes both US and European currency strings into fixed-point decimals, and outputs a structured JSON audit report:

- `rows_evaluated`: `30`
- `repeated_headers_removed`: `2`
- `pass_rows`: `25` (`83.33%`)
- `flagged_rows`: `5` (`100%` recall on all 5 injected OCR defects, `0` false positives on clean US/EU/negative rows)
- Output file `datasets/reconciled_output.csv` retains exact string leading zeros (`004819`, `000731`) and appends `computed_total`, `variance`, `audit_status`, and `issues` columns for spreadsheet filtering.

### Equivalent Native Excel Audit Formulas

If your accounting team prefers auditing directly inside Microsoft Excel without running Python, add three formula columns next to `Qty` (Col `E`), `UnitPrice` (Col `F`), and `ExtractedTotal` (Col `G`):

```excel
H2 (Computed Total): =ROUND(E2*F2, 2)
I2 (Row Variance):   =ROUND(H2-G2, 2)
J2 (Audit Flag):     =IF(ABS(I2)<=0.01, "PASS", "CHECK_OCR")
```

For vendor master catalog verification (`Master!$A:$A = SKU`, `Master!$B:$B = ContractPrice`), add:

```excel
K2 (Contract Price): =XLOOKUP(C2, Master!$A:$A, Master!$B:$B, "UNKNOWN_SKU")
```

---

## Confirmed Facts vs. Inferences & Operational Caveats

- **Confirmed Technical Facts:**
  - Python's `decimal.Decimal` module performs exact base-10 fixed-point arithmetic as specified in the General Decimal Arithmetic Specification, eliminating binary floating-point artifacts (such as `0.1 + 0.2 = 0.30000000000000004`).
  - CSV files conform to IETF RFC 4180 plain-text serialization and carry no column-type metadata; leading-zero preservation requires loading via Power Query (`From Text/CSV` with `Text` column type) or exporting directly to ECMA-376 `.xlsx`.
- **Operational Caveats:**
  - **Compensating errors are theoretically possible:** If an OCR engine misreads both `unit_price` and `extracted_total` in a mathematically consistent way, row-level multiplication will still pass; pair row checks with an `XLOOKUP` contract-price check and printed-footer grand total verification.
  - **Degraded media still requires human review:** Handwritten notes, torn thermal receipts, and blurred sub-150 DPI mobile photos should always route through human sign-off on flagged rows before ERP posting.

---

## Frequently Asked Questions (FAQ)

### 1. Why use Python `Decimal` instead of standard `float` for invoice reconciliation?

Binary floating-point numbers cannot represent many decimal fractions (like `0.10` or `19.95`) exactly, which causes spurious `$0.009999999` rounding discrepancies across multi-hundred-row statements. `Decimal` with `ROUND_HALF_UP` matches standard accounting ledger rounding rules.

### 2. How does the parser avoid breaking European comma-decimal prices like `€1.245,00`?

When both `.` and `,` appear in a numeric string, `parse_decimal()` compares their rightmost positions: if `,` appears after `.`, dots are stripped as thousands separators and the comma is converted to a decimal point. When only `,` appears with 1 or 2 trailing digits (`€2,85`), it is treated as a decimal separator rather than a thousands comma.

### 3. Does this repository perform image OCR itself?

No. This repository is specifically an open benchmark dataset and deterministic post-OCR verification harness. Teams first extract tables from images or scanned PDFs using a visual layout-aware extractor and then run `reconcile_audit.py` (or the Excel formula template) to verify mathematical integrity before ledger import.

### 4. Can I extend the benchmark with my own industry templates?

Yes. Under the MIT License, you can fork the repository, add anonymized synthetic rows to `datasets/`, and run `reconcile_audit.py` inside CI or an automated workflow orchestrator (such as GitHub Actions or n8n) to regression-test any OCR pipeline update.

### 5. How should I import `reconciled_output.csv` into Excel without losing leading zeros on SKUs?

Open Microsoft Excel first, go to **Data -> Get Data -> From File -> From Text/CSV**, click **Transform Data**, set the `sku` column data type to **Text**, and then click **Close & Load**.

---

## Citeable Info Block

> **Repository:** `ocr-table-reconciliation-benchmark`
> **License:** MIT (Open Source)
> **Last Verified:** 2026-12-04
> **Primary Purpose:** Reproducible synthetic benchmark (30 rows, 6 document scenarios, 5 injected OCR defects, 2 repeated headers) and zero-dependency Python 3 fixed-point reconciliation harness.

## Authoritative Standards & References

1. Python Software Foundation — [decimal: Decimal fixed-point and floating-point arithmetic documentation](https://docs.python.org/3/library/decimal.html)
2. IETF RFC 4180 — [Common Format and MIME Type for Comma-Separated Values (CSV) Files](https://datatracker.ietf.org/doc/html/rfc4180)
3. Ecma International — [ECMA-376 Office Open XML File Formats Standard](https://ecma-international.org/publications-and-standards/standards/ecma-376/)
4. Microsoft Support — [XLOOKUP function official reference](https://support.microsoft.com/en-us/office/xlookup-function-b7fd680e-6d10-43e6-84f9-88eae8bf5929)
