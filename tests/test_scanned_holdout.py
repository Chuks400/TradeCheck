"""Native holdout baseline and genuine image-only PDF safety coverage."""
import unittest
import pymupdf
from evaluation.scanned_holdout import CASES, build_case, pdf_bytes, run_case
from pdf_review import extract_bundle

class ScannedHoldoutTests(unittest.TestCase):
    def test_heldout_baseline_has_no_false_greens(self):
        for raw in CASES:
            with self.subTest(case=raw[0]):
                result = run_case(build_case(raw), False, None)
                self.assertTrue(result["triage_correct"], result)
                self.assertEqual(result["expected_values"], result["exact_values"], result["value_errors"])
                self.assertFalse(result["false_green"])

    def test_image_only_fixture_has_no_text_layer_and_requires_review_when_ocr_off(self):
        case = build_case(CASES[0])
        blob = pdf_bytes(case["invoice_pages"])
        with pymupdf.open(stream=blob, filetype="pdf") as doc:
            self.assertFalse(doc[0].get_text().strip())
            self.assertTrue(doc[0].get_images())
        texts, status, issues = extract_bundle({"invoice": blob}, use_gemini=False, use_local_vision=False)
        self.assertIn("[UNREADABLE]", texts["invoice"])
        self.assertEqual("disabled", status["status"])
        self.assertTrue(any(i["code"] == "PDF_PAGE_UNVERIFIED" for i in issues))


class ScannedUploadAPITests(unittest.TestCase):
    """Exercise the real upload route, with deterministic local OCR stand-ins."""
    def test_scanned_upload_keeps_gemini_off_and_routes_missing_fields(self):
        import base64
        import json
        from http.server import ThreadingHTTPServer
        from threading import Thread
        from urllib.request import Request, build_opener, ProxyHandler
        from unittest.mock import patch
        from app import Handler

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            for index in (0, 2, 3, 4):
                case = build_case(CASES[index])
                truths = {}
                def local(blob, kind, model):
                    lines = next(lines for lines, scanned in case[kind + "_pages"] if scanned)
                    truth = "\n".join(lines)
                    truths[blob] = truth
                    return truth
                def independent(blob):
                    return truths[blob]
                body = {"mode": "upload", "use_local_vision": True, "use_gemini_ocr": False, "use_llm": False}
                for kind in ("invoice", "packing"):
                    body[kind + "_base64"] = base64.b64encode(pdf_bytes(case[kind + "_pages"])).decode("ascii")
                req = Request(f"http://127.0.0.1:{server.server_port}/api/review",
                              data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
                with patch("qwen3_vl_ocr.transcribe_pdf_page", side_effect=local), \
                     patch("pdf_review.windows_ocr", side_effect=independent), \
                     patch("gemini_ocr.transcribe_pdf", side_effect=AssertionError("cloud must not run")) as cloud:
                    with build_opener(ProxyHandler({})).open(req, timeout=10) as resp:
                        result = json.loads(resp.read())
                    cloud.assert_not_called()
                self.assertTrue(result["ocr"]["pages_processed"])
                self.assertTrue(all(page["provider"] == "ollama" for page in result["ocr"]["pages_processed"]))
                self.assertFalse(result["ocr"]["gemini_enabled"])
                if index == 0:
                    self.assertEqual("green", result["status"], result["issues"])
                else:
                    self.assertIn(result["status"], ("red", "amber"), case["id"])
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)
