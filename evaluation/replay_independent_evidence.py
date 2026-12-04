"""Reproduce field-level Windows OCR evidence for the image-only clean holdout."""
from __future__ import annotations
import json
from pathlib import Path
from independent_ocr import windows_ocr, inspect_field_evidence

root = Path(__file__).resolve().parents[1]
live = json.loads((root / "results" / "scanned_holdout_live.json").read_text(encoding="utf8"))
case = next(c for c in live["cases"] if c["case"] == "H01_clean_both_scanned")
pages = {}
for kind in ("invoice", "packing"):
    pdf = root / "results" / "scanned_holdout_fixtures" / ("H01_clean_both_scanned_" + kind + ".pdf")
    independent = windows_ocr(pdf.read_bytes())
    pages[kind] = inspect_field_evidence(case["transcript"][kind], independent)
    print(kind, pages[kind])
report = {
    "source": "results/scanned_holdout_live.json (original Qwen3-VL transcripts)",
    "fixture": "H01_clean_both_scanned (entirely synthetic image-only PDF pair)",
    "evaluation": "Heuristic field/cell evidence, NOT independent validation or approval",
    "gemini_enabled": False,
    "model_calls_during_replay": 0,
    "pages": pages,
    "total_supported_cells": sum(p["supported_values"] for p in pages.values()),
    "total_examined_cells": sum(p["examined_values"] for p in pages.values()),
    "status_stays_amber": True,
    "important_limitation": "Matching OCR text can still miss an entire row; review original pages and any unconfirmed values.",
}
dest = root / "results" / "scanned_h01_independent_evidence.json"
dest.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf8")
print("Saved:", dest)
