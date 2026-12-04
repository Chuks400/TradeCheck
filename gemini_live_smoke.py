"""Live, low-cost Gemini PDF vision smoke test using a synthetic image-only invoice."""
from __future__ import annotations
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
import fitz
from gemini_ocr import MODEL, transcribe_pdf, GeminiUnavailable

EXPECTED = [
    "INV-GEMINI-001", "CT-100", "120", "4.50", "540.00",
    "PS-200", "80", "6.25", "500.00", "200", "1040.00",
]


def build_scanned_test_pdf() -> bytes:
    source = fitz.open()
    page = source.new_page(width=595, height=842)
    page.insert_text((55, 65), "COMMERCIAL INVOICE", fontsize=18, fontname="helv")
    page.insert_text((55, 100), "Invoice No: INV-GEMINI-001", fontsize=12)
    page.insert_text((55, 125), "Currency: USD", fontsize=11)
    rows = [
        ("Description", "SKU", "Quantity", "Unit Price", "Line Total"),
        ("Cotton T-Shirt", "CT-100", "120", "4.50", "540.00"),
        ("Polo Shirt", "PS-200", "80", "6.25", "500.00"),
    ]
    xs = [55, 220, 300, 375, 465]
    y = 190
    for row in rows:
        page.draw_line((50, y - 8), (545, y - 8), color=(0, 0, 0), width=0.8)
        for x, value in zip(xs, row):
            page.insert_text((x, y), value, fontsize=9, fontname="helv")
        y += 38
    page.draw_line((50, y - 8), (545, y - 8), color=(0, 0, 0), width=0.8)
    page.insert_text((55, y + 25), "Total Quantity: 200", fontsize=11)
    page.insert_text((55, y + 48), "Invoice Total: USD 1040.00", fontsize=11)
    pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
    image_bytes = pix.tobytes("png")
    source.close()
    scanned = fitz.open()
    scanned_page = scanned.new_page(width=595, height=842)
    scanned_page.insert_image(scanned_page.rect, stream=image_bytes)
    result = scanned.tobytes()
    scanned.close()
    return result


def score_transcript(transcript: str) -> dict:
    normalized = re.sub(r"\s+", " ", transcript)
    found, missing = [], []
    for token in EXPECTED:
        if token in normalized:
            found.append(token)
        else:
            missing.append(token)
    return {
        "expected_tokens": EXPECTED,
        "detected_tokens": found,
        "missing_tokens": missing,
        "token_recall": round(len(found) / len(EXPECTED), 4),
        "all_critical_tokens_detected": not missing,
    }


def run_live_test() -> dict:
    started = time.perf_counter()
    report = {
        "test": "Gemini live scanned-PDF OCR smoke test",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "model": MODEL,
        "dataset": "synthetic fictional invoice rendered as an image-only PDF",
        "data_classification": "synthetic; contains no real customer or shipment information",
        "api_connected": False,
    }
    try:
        pdf = build_scanned_test_pdf()
        transcript = transcribe_pdf(pdf, "invoice")
        report["api_connected"] = True
        report["transcription"] = transcript
        report["ocr_evaluation"] = score_transcript(transcript)
        report["status"] = "PASS" if report["ocr_evaluation"]["all_critical_tokens_detected"] else "PARTIAL"
    except GeminiUnavailable as exc:
        report["status"] = "API_ERROR"
        report["error"] = str(exc)
    except Exception as exc:
        report["status"] = "TEST_ERROR"
        report["error"] = f"{type(exc).__name__}: {exc}"
    report["elapsed_ms"] = round((time.perf_counter() - started) * 1000, 1)
    return report


if __name__ == "__main__":
    report = run_live_test()
    output = Path(__file__).resolve().parent / "results" / "gemini_live_api_smoke.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "transcription"}, indent=2))
    print(f"Full report saved to: {output}")
