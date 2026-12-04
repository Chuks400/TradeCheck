"""Offline deterministic reanalysis of the archived Qwen3-VL scanned holdout.

Never contacts Ollama, Gemini, or the network; original live report is immutable.
"""
from __future__ import annotations
import json
from pathlib import Path
from evaluation.scanned_holdout import ROOT, CASES, build_case, score
from llm_review import review_with_local_llm

SOURCE = ROOT / "results" / "scanned_holdout_live.json"
DEST = ROOT / "results" / "scanned_holdout_postprocessed.json"
RANK = {"green": 0, "amber": 1, "red": 2}

def main():
    old = json.loads(SOURCE.read_text(encoding="utf-8"))
    expected_cases = {name: build_case(raw) for raw in CASES for name in [raw[0]]}
    rows = []
    for recorded in old["cases"]:
        identifier = recorded["case"]
        transcript = recorded.get("transcript") or {}
        if set(transcript) != {"invoice", "packing"} or identifier not in expected_cases:
            raise ValueError("Saved live case has no complete source transcript: " + identifier)
        # Deterministic rule checks ONLY: no LLM/Gemini/provider extraction.
        reviewed = review_with_local_llm(transcript["invoice"], transcript["packing"], use_llm=False)
        current = score(expected_cases[identifier], reviewed)
        # A rule-only replay cannot erase flags from the already-observed scanned
        # OCR coverage. Keep at least the original live review level.
        safe_status = max((current["status_actual"], recorded["status_actual"]), key=RANK.__getitem__)
        current["status_actual"] = safe_status
        current["triage_correct"] = safe_status == recorded["status_expected"] or (
            recorded["status_expected"] == "not_green" and safe_status in ("red", "amber"))
        current["false_green"] = recorded["status_expected"] != "green" and safe_status == "green"
        rows.append({
            "case": identifier,
            "previous_live_exact_values": recorded["exact_values"],
            "previous_live_status": recorded["status_actual"],
            "deterministic_status_without_ocr_flags": reviewed["status"],
            **current,
            "ocr_review_flags_preserved": True,
            "transcript_reused_no_new_ai_calls": True,
        })
    report = {
        "classification": old["classification"],
        "mode": "offline_deterministic_replay_of_saved_live_vision_transcripts",
        "source": "results/scanned_holdout_live.json",
        "model_used_in_original_run": old["model"],
        "live_extraction_latency_and_original_metrics_unchanged": True,
        "gemini_enabled": False,
        "ollama_calls_during_replay": 0,
        "cases": rows,
        "completed_cases": len(rows),
        "false_greens": sum(r["false_green"] for r in rows),
        "triage_correct": sum(r["triage_correct"] for r in rows),
        "exact_values": sum(r["exact_values"] for r in rows),
        "expected_values": sum(r["expected_values"] for r in rows),
    }
    DEST.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    for row in rows:
        print(row["case"], row["exact_values"], "/", row["expected_values"], row["status_actual"])
    print("Summary:", report["exact_values"], "/", report["expected_values"],
          "false greens", report["false_greens"], "correct triage", report["triage_correct"])
    print("Report:", DEST)

if __name__ == "__main__":
    main()
