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
        self.assertTrue(any(i["code"] == "GEMINI_PAGE_BUDGET_REACHED" for i in issues))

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
