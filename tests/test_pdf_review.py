"""Page-by-page PDF extraction and review-routing regression tests."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
import fitz

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pdf_review import extract_bundle, apply_coverage


def two_page_pdf():
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Invoice No: TX-1")
    doc.new_page()  # Simulated image-only scan page
    data = doc.tobytes()
    doc.close()
    return data


def three_scanned_pages_pdf():
    doc = fitz.open()
    for _ in range(3):
        doc.new_page()  # Simulated scan page with no selectable text
    data = doc.tobytes()
    doc.close()
    return data


class PDFPageCoverageTests(unittest.TestCase):
    def test_mixed_native_and_scanned_pages_are_not_silently_accepted(self):
        texts, status, issues = extract_bundle({"invoice": two_page_pdf()}, False)
        self.assertIn("Invoice No: TX-1", texts["invoice"])
        self.assertIn("[UNREADABLE]", texts["invoice"])
        self.assertEqual("disabled", status["status"])
        self.assertTrue(any(i["code"] == "PDF_PAGE_UNVERIFIED" for i in issues))

    def test_gemini_page_transcription_still_requires_manual_review(self):
        texts, status, issues = extract_bundle(
            {"invoice": two_page_pdf()}, True,
            transcriber=lambda _pdf, _kind: "Invoice No: TX-1\n[UNREADABLE]"
        )
        self.assertIn("[UNREADABLE]", texts["invoice"])
        self.assertEqual("applied", status["status"])
        self.assertEqual(1, len(status["pages_processed"]))
        self.assertTrue(any(i["code"] == "AI_OCR_TRANSCRIPTION_REVIEW" for i in issues))

    def test_failed_page_transcription_is_visible_and_not_green(self):
        from gemini_ocr import GeminiUnavailable
        def fail(_pdf, _kind):
            raise GeminiUnavailable("mock failure")
        texts, status, issues = extract_bundle({"invoice": two_page_pdf()}, True, transcriber=fail)
        self.assertEqual("fallback", status["status"])
        self.assertIn("[UNREADABLE]", texts["invoice"])
        self.assertTrue(any(i["code"] == "GEMINI_OCR_STOPPED" for i in issues))

    def test_local_qwen3_vl_transcribes_scanned_page_without_cloud_flag(self):
        calls = []
        def local(_pdf, kind, model):
            calls.append((kind, model))
            return "Invoice No: TX-1\\nQuantity: 25\\nCartons: 2"
        _texts, status, issues = extract_bundle(
            {"invoice": two_page_pdf()}, False,
            use_local_vision=True, local_transcriber=local,
            independent_transcriber=lambda _: "Invoice No: TX-1\\nQuantity: 25\\nCartons: 2"
        )
        self.assertEqual([("invoice", "qwen3-vl:2b-instruct")], calls)
        self.assertEqual("qwen3-vl", status["page_coverage"]["invoice"][1]["method"])
        self.assertEqual("ollama", status["pages_processed"][0]["provider"])
        self.assertFalse(any(i["code"] == "AI_OCR_TRANSCRIPTION_REVIEW" for i in issues))
        self.assertFalse(any(i["code"] == "PDF_PAGE_UNVERIFIED" for i in issues))
        self.assertEqual("matched", status["page_coverage"]["invoice"][1]["independent_corroboration"])
        self.assertFalse(any(i["code"] == "LOCAL_VISION_UNCORROBORATED" for i in issues))

    def test_local_vision_disagreement_cannot_be_green(self):
        _texts, status, issues = extract_bundle(
            {"invoice": two_page_pdf()}, use_local_vision=True,
            local_transcriber=lambda *_: "Invoice No: TX-1\nQuantity: 25",
            independent_transcriber=lambda _: "Invoice No: TX-1\nQuantity: 26",
        )
        self.assertEqual("mismatch", status["page_coverage"]["invoice"][1]["independent_corroboration"])
        evidence = status["page_coverage"]["invoice"][1]["independent_field_evidence"]
        self.assertEqual(2, evidence["examined_values"])
        self.assertEqual(1, evidence["supported_values"])
        self.assertEqual(["Quantity"], evidence["unconfirmed_fields"])
        self.assertTrue(any(i["code"] == "LOCAL_VISION_UNCORROBORATED" and "Quantity" in i["detail"] for i in issues))
        result = {"status": "green", "issues": [], "summary": {
            "checks": 10, "flags": 0, "critical": 0, "review": 0, "processing_ms": 2.0}}
        self.assertEqual("amber", apply_coverage(result, status, issues)["status"])

    def test_missing_independent_ocr_is_not_a_green_page(self):
        def unavailable(_):
            raise RuntimeError("not available")
        _texts, status, issues = extract_bundle(
            {"invoice": two_page_pdf()}, use_local_vision=True,
            local_transcriber=lambda *_: "Quantity: 25",
            independent_transcriber=unavailable,
        )
        self.assertEqual("unavailable", status["page_coverage"]["invoice"][1]["independent_corroboration"])
        self.assertTrue(any(i["code"] == "LOCAL_VISION_UNCORROBORATED" for i in issues))

    def test_local_provider_does_not_retry_after_error_with_gemini_enabled(self):
        from qwen3_vl_ocr import LocalVisionUnavailable
        local_calls, cloud_calls = [], []
        def local(*_):
            local_calls.append(1)
            raise LocalVisionUnavailable("test")
        def cloud(*_):
            cloud_calls.append(1)
            return "Invoice number: TX-1"
        _, status, _ = extract_bundle(
            {"invoice": three_scanned_pages_pdf()}, True, cloud,
            use_local_vision=True, local_transcriber=local,
        )
        self.assertEqual(1, len(local_calls))
        self.assertEqual(2, len(cloud_calls))
        self.assertTrue(status["local_vision_stopped_on_error"])
        self.assertFalse(status["gemini_stopped_on_error"])


    def test_local_vision_failure_uses_gemini_only_when_cloud_opted_in(self):
        from qwen3_vl_ocr import LocalVisionUnavailable
        calls = []
        def local(*_):
            raise LocalVisionUnavailable("synthetic local failure")
        def cloud(_pdf, kind):
            calls.append(kind)
            return "Invoice No: TX-1\\nQuantity: 25"
        _texts, status, _issues = extract_bundle(
            {"invoice": two_page_pdf()}, True, transcriber=cloud,
            use_local_vision=True, local_transcriber=local
        )
        self.assertEqual(["invoice"], calls)
        self.assertEqual("gemini", status["page_coverage"]["invoice"][1]["method"])
        self.assertEqual("gemini", status["pages_processed"][0]["provider"])

    def test_local_qwen3_vl_unreadable_cell_is_routed_for_review(self):
        _texts, _status, issues = extract_bundle(
            {"invoice": two_page_pdf()}, False,
            use_local_vision=True,
            local_transcriber=lambda *_: "Invoice No: TX-1\\nQuantity: [UNREADABLE]"
        )
        self.assertTrue(any(i["code"] == "AI_OCR_UNREADABLE" for i in issues))

    def test_local_vision_failure_does_not_silently_pass_scanned_page(self):
        from qwen3_vl_ocr import LocalVisionUnavailable
        def fail(*_):
            raise LocalVisionUnavailable("synthetic local failure")
        texts, status, issues = extract_bundle(
            {"invoice": two_page_pdf()}, False,
            use_local_vision=True, local_transcriber=fail
        )
        self.assertIn("[UNREADABLE]", texts["invoice"])
        self.assertTrue(any(i["code"] == "LOCAL_VISION_STOPPED" for i in issues))
        self.assertEqual("fallback", status["status"])

    def test_gemini_page_requests_are_capped_at_two_per_review(self):
        calls = []
        def transcribe(_pdf, _kind):
            calls.append(1)
            return "Synthetic OCR transcript"
        _texts, status, issues = extract_bundle(
            {"invoice": three_scanned_pages_pdf()}, True, transcriber=transcribe
        )
        self.assertEqual(2, len(calls))
        self.assertEqual("partial_failure", status["status"])
        self.assertEqual(2, status["page_limit_per_review"])
        self.assertEqual("unverified", status["page_coverage"]["invoice"][2]["method"])
        self.assertTrue(any(i["code"] == "VISION_PAGE_BUDGET_REACHED" for i in issues))

    def test_gemini_stops_after_first_api_failure(self):
        from gemini_ocr import GeminiUnavailable
        calls = []
        def fail(_pdf, _kind):
            calls.append(1)
            raise GeminiUnavailable("synthetic 503")
        _texts, status, issues = extract_bundle(
            {"invoice": three_scanned_pages_pdf()}, True, transcriber=fail
        )
        self.assertEqual(1, len(calls))
        self.assertEqual("fallback", status["status"])
        self.assertTrue(any(i["code"] == "GEMINI_OCR_STOPPED" for i in issues))

    def test_apply_coverage_updates_overall_triage(self):
        result = {"status": "green", "issues": [], "summary": {
            "checks": 10, "flags": 0, "critical": 0, "review": 0, "processing_ms": 2.0
        }}
        status = {"extraction_ms": 1.0, "status": "fallback"}
        applied = apply_coverage(result, status, [{
            "severity": "amber", "code": "PDF_PAGE_UNVERIFIED", "field": "invoice",
            "label": "Invoice page", "detail": "unreadable", "action": "inspect",
            "source_documents": ["invoice"]
        }])
        self.assertEqual("amber", applied["status"])
        self.assertEqual(1, applied["summary"]["review"])
        self.assertEqual(3.0, applied["summary"]["processing_ms"])


if __name__ == "__main__":
    unittest.main()
