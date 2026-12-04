"""Held-out fictional textile fixtures and baseline/live local OCR evaluation.

This is a synthetic holdout, NOT production data or independently sourced company records.
Run baseline first, then live after the model has been installed. Gemini is always OFF.
"""
from __future__ import annotations
import argparse
import json
from decimal import Decimal
from pathlib import Path
import sys
from time import perf_counter

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pdf_review import extract_bundle, apply_coverage
from llm_review import review_with_local_llm
from qwen3_vl_ocr import DEFAULT_VISION_MODEL

ROWS = [
    {"sku": "KN-A7", "description": "Rib cotton vest", "size": "M", "color": "Blue", "quantity": "80", "unit_price": "5.50", "line_total": "440.00", "cartons": "4", "gross_kg": "36", "net_kg": "32"},
    {"sku": "WV-B4", "description": "Linen blend shirt", "size": "L", "color": "Sand", "quantity": "120", "unit_price": "7.25", "line_total": "870.00", "cartons": "6", "gross_kg": "54", "net_kg": "48"},
    {"sku": "FL-C9", "description": "Fleece pullover", "size": "S", "color": "Black", "quantity": "45", "unit_price": "12.80", "line_total": "576.00", "cartons": "3", "gross_kg": "28", "net_kg": "25"},
]
CASES = [
    ("H01_clean_both_scanned", "green", "both", None),
    ("H02_quantity_discrepancy", "red", "packing", "quantity"),
    ("H03_missing_invoice_number", "not_green", "invoice", "invoice_number"),
    ("H04_missing_row_net_weight", "not_green", "packing", "net_kg"),
    ("H05_mixed_pdf_missing_price", "not_green", "mixed_invoice", "unit_price"),
]
PRODUCT = ("sku", "description", "size", "color", "quantity")
INV_COLS = PRODUCT + ("unit_price", "line_total")
PACK_COLS = PRODUCT + ("cartons", "gross_kg", "net_kg")
HEADERS = dict(zip(INV_COLS, ("Style No", "Description", "Size", "Colour", "Quantity (pcs)", "Unit Price (USD)", "Amount (USD)")))
HEADERS.update(cartons="Cartons", gross_kg="Gross Weight (kg)", net_kg="Net Weight (kg)")


def build_case(case):
    name, expected, scan, fault = case
    inv_rows = [{k: r[k] for k in INV_COLS} for r in ROWS]
    pack_rows = [{k: r[k] for k in PACK_COLS} for r in reversed(ROWS)]
    if fault == "quantity":
        pack_rows[1]["quantity"] = "110"
    if fault == "net_kg":
        pack_rows[1]["net_kg"] = None
    if fault == "unit_price":
        inv_rows[1]["unit_price"] = None
    number = "TX-" + name[:3] + "-A7"
    common = {"invoice_number": number, "exporter": "River Loom Ltd (FICTIONAL)",
              "consignee": "Sample Coast Stores (FICTIONAL)", "po_number": "PO-" + name[:3] + "-K9",
              "origin": "China"}
    a = dict(common, invoice_date="2026-12-02", currency="USD", terms="FOB", quantity="245",
             total_value_usd="1886.00", cartons="13")
    b = dict(common, quantity=str(sum(int(r["quantity"]) for r in pack_rows)), cartons="13", gross_kg="118", net_kg="105")
    if fault == "invoice_number":
        a["invoice_number"] = None
    field_labels = {"invoice_number": "Invoice No", "invoice_date": "Invoice Date", "exporter": "Exporter",
                    "consignee": "Consignee", "po_number": "Purchase Order", "origin": "Country of Origin",
                    "currency": "Currency", "terms": "Terms of Delivery", "quantity": "Total Quantity",
                    "total_value_usd": "Total Value (USD)", "cartons": "Cartons", "gross_kg": "Gross Weight (kg)", "net_kg": "Net Weight (kg)"}
    def document(fields, rows, cols, title):
        top = [title, "SYNTHETIC HOLDOUT - FICTIONAL DATA"]
        tail = []
        for k, v in fields.items():
            if v is None:
                continue
            target = tail if k in ("quantity", "total_value_usd", "cartons", "gross_kg", "net_kg") else top
            target.append(field_labels[k] + ": " + v)
        table = [" | ".join(HEADERS[k] for k in cols)]
        table += [" | ".join(row[k] or "" for k in cols) for row in rows]
        return top, table + tail
    inv_top, inv_body = document(a, inv_rows, INV_COLS, "COMMERCIAL INVOICE")
    pack_top, pack_body = document(b, pack_rows, PACK_COLS, "PACKING LIST")
    return {"id": name, "expected": expected, "scan": scan, "fault": fault,
            "invoice_fields": a, "packing_fields": b, "invoice_rows": inv_rows, "packing_rows": pack_rows,
            "invoice_pages": [(inv_top, False), (inv_body, True)] if scan == "mixed_invoice" else [(inv_top + inv_body, scan in ("invoice", "both"))],
            "packing_pages": [(pack_top + pack_body, scan in ("packing", "both"))]}


def pdf_bytes(pages, force_native=False):
    """Render true image-only pages; no hidden text layer or OCR overlay."""
    out = pymupdf.open()
    for lines, scanned in pages:
        with pymupdf.open() as source:
            # Landscape page makes wider product tables fully visible.
            p = source.new_page(width=842, height=595)
            for i, line in enumerate(lines):
                size = 12 if i < 2 else 11
                if pymupdf.get_text_length(line, fontname="helv", fontsize=size) > 782:
                    raise ValueError("Fixture text would clip: " + line)
                p.insert_text((28, 34 + i * 22), line, fontsize=size)
            if scanned and not force_native:
                pix = p.get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
                image_page = out.new_page(width=842, height=595)
                image_page.insert_image(image_page.rect, stream=pix.tobytes("png"))
                assert not image_page.get_text().strip()
            else:
                out.insert_pdf(source)
    blob = out.tobytes(garbage=4, deflate=True)
    out.close()
    return blob


def equal_field(expected, actual):
    if expected is None:
        return actual in (None, "")
    if actual is None:
        return False
    try:
        return Decimal(expected) == Decimal(str(actual))
    except Exception:
        return expected == str(actual)


def score(case, result):
    field_errors = []
    exact = 0
    total = 0
    for kind in ("invoice", "packing"):
        for key, expected in case[kind + "_fields"].items():
            total += 1
            actual = result[kind + "_fields"].get(key)
            if equal_field(expected, actual):
                exact += 1
            else:
                field_errors.append({"document": kind, "field": key, "expected": expected, "actual": actual})
        actual_rows = result.get("line_items", {}).get(kind, [])
        keyed_actual = {(r.get("sku"), r.get("size"), r.get("color")): r for r in actual_rows}
        for expected_row in case[kind + "_rows"]:
            key = tuple(expected_row[k] for k in ("sku", "size", "color"))
            actual_row = keyed_actual.get(key, {})
            for field, expected in expected_row.items():
                total += 1
                actual = actual_row.get(field)
                if equal_field(expected, actual) and actual_row:
                    exact += 1
                else:
                    field_errors.append({"document": kind, "row": key, "field": field, "expected": expected, "actual": actual})
        if len(actual_rows) != len(case[kind + "_rows"]):
            field_errors.append({"document": kind, "field": "row_count", "expected": len(case[kind + "_rows"]), "actual": len(actual_rows)})
    expected = case["expected"]
    status = result["status"]
    return {"status_expected": expected, "status_actual": status,
            "triage_correct": status == expected or (expected == "not_green" and status in ("amber", "red")),
            "false_green": expected != "green" and status == "green",
            "exact_values": exact, "expected_values": total, "value_errors": field_errors}


def run_case(case, live, model):
    started = perf_counter()
    pdfs = {kind: pdf_bytes(case[kind + "_pages"], force_native=not live) for kind in ("invoice", "packing")}
    def block_cloud(*args):
        raise AssertionError("Gemini must never run in this benchmark")
    text, ocr, coverage = extract_bundle(pdfs, use_gemini=False, transcriber=block_cloud,
                                       use_local_vision=live, local_vision_model=model)
    result = review_with_local_llm(text["invoice"], text["packing"], use_llm=False)
    result = apply_coverage(result, ocr, coverage)
    return dict(case=case["id"], layout=case["scan"], fault=case["fault"],
                elapsed_seconds=round(perf_counter()-started, 3),
                **score(case, result),
                ocr=ocr, issues=[{"code": i["code"], "severity": i["severity"], "field": i["field"]} for i in result["issues"]],
                transcript=text if live else None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--case", choices=[c[0] for c in CASES])
    parser.add_argument("--model", default=DEFAULT_VISION_MODEL)
    parser.add_argument("--write-fixtures", action="store_true", help="Save the actual scanned/native PDF test pairs and ground truth.")
    args = parser.parse_args()
    if args.write_fixtures:
        folder = ROOT / "results" / "scanned_holdout_fixtures"
        folder.mkdir(parents=True, exist_ok=True)
        for raw in CASES:
            case = build_case(raw)
            for kind in ("invoice", "packing"):
                (folder / (case["id"] + "_" + kind + ".pdf")).write_bytes(pdf_bytes(case[kind + "_pages"]))
            truth = {k: v for k, v in case.items() if not k.endswith("_pages")}
            (folder / (case["id"] + "_ground_truth.json")).write_text(json.dumps(truth, indent=2), encoding="utf-8")
        print("FIXTURES:", folder, flush=True)
        return
    report = {"classification": "synthetic holdout, not company records", "mode": "live_local_vision" if args.live else "native_baseline",
              "model": args.model if args.live else None, "gemini_enabled": False, "cases": []}
    path = ROOT / "results" / ("scanned_holdout_live.json" if args.live else "scanned_holdout_baseline.json")
    if args.case:
        path = path.with_name(path.stem + "_" + args.case + ".json")
    for raw in CASES:
        if args.case and args.case != raw[0]:
            continue
        case = build_case(raw)
        # Local-only. Report real failures, don't convert them into extraction successes.
        try:
            result = run_case(case, args.live, args.model)
        except Exception as exc:
            result = {"case": case["id"], "error": type(exc).__name__ + ": " + str(exc)}
        report["cases"].append(result)
        path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        print(case["id"], {k: result.get(k) for k in ("status_expected", "status_actual", "exact_values", "expected_values", "false_green", "elapsed_seconds", "error")}, flush=True)
        # If live OCR stops on failure, stop the independent run instead of repeatedly requesting a broken provider.
        if args.live and (result.get("error") or result.get("ocr", {}).get("local_vision_stopped_on_error")):
            report["stopped_after_case"] = case["id"]
            break
    report["completed_cases"] = len(report["cases"])
    report["false_greens"] = sum(c.get("false_green", False) for c in report["cases"])
    report["triage_correct"] = sum(c.get("triage_correct", False) for c in report["cases"])
    report["exact_values"] = sum(c.get("exact_values", 0) for c in report["cases"])
    report["expected_values"] = sum(c.get("expected_values", 0) for c in report["cases"])
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("REPORT:", path, flush=True)


if __name__ == "__main__":
    main()
