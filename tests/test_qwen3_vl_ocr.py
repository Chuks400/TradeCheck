"""Qwen3-VL local vision OCR tests; no live model or network required."""
import base64
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
import fitz

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qwen3_vl_ocr import transcribe_pdf_page, LocalVisionUnavailable

class FakeResponse:
    def __init__(self, payload): self.payload = payload
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self, size=-1): return json.dumps(self.payload).encode("utf-8")

def one_page_pdf():
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Synthetic invoice")
    data = doc.tobytes()
    doc.close()
    return data

class Qwen3VLOCRTests(unittest.TestCase):
    def test_renders_pdf_and_sends_image_to_local_ollama(self):
        captured = {}
        def fake_urlopen(request, timeout):
            captured["url"] = request.full_url
            captured["timeout"] = timeout
            captured["body"] = json.loads(request.data.decode("utf-8"))
            return FakeResponse({"done": True, "done_reason": "stop", "message": {"content": "Invoice No: INV-001\\nQuantity: 25"}})
        with patch("qwen3_vl_ocr.urlopen", fake_urlopen):
            result = transcribe_pdf_page(one_page_pdf(), "invoice", "qwen3-vl:2b")
        self.assertIn("Invoice No: INV-001", result)
        self.assertEqual("http://127.0.0.1:11434/api/chat", captured["url"])
        self.assertEqual("qwen3-vl:2b", captured["body"]["model"])
        image = captured["body"]["messages"][0]["images"][0]
        self.assertTrue(base64.b64decode(image).startswith(b"\xff\xd8"))
        self.assertEqual(180, captured["timeout"])
        self.assertFalse(captured["body"]["think"])

    def test_rejects_truncated_or_empty_transcription(self):
        for payload in (
            {"done": True, "done_reason": "length", "message": {"content": "partial"}},
            {"done": False, "message": {"content": "partial"}},
            {"done": True, "done_reason": "stop", "message": {"content": ""}},
        ):
            with self.subTest(payload=payload):
                with patch("qwen3_vl_ocr.urlopen", return_value=FakeResponse(payload)):
                    with self.assertRaises(LocalVisionUnavailable):
                        transcribe_pdf_page(one_page_pdf(), "invoice")


    def test_rejects_invalid_pdf(self):
        with self.assertRaises(ValueError):
            transcribe_pdf_page(b"not a pdf", "invoice")

    def test_rejects_invalid_model_name(self):
        with self.assertRaises(ValueError):
            transcribe_pdf_page(one_page_pdf(), "invoice", "https://evil.test")

    def test_rejects_cloud_model_tag(self):
        with self.assertRaises(ValueError):
            transcribe_pdf_page(one_page_pdf(), "invoice", "qwen3-vl:235b-cloud")

    def test_missing_ollama_model_is_reported(self):
        from urllib.error import HTTPError
        def missing(*args, **kwargs):
            raise HTTPError("http://127.0.0.1", 404, "missing", {}, None)
        with patch("qwen3_vl_ocr.urlopen", missing):
            with self.assertRaisesRegex(LocalVisionUnavailable, "ollama pull qwen3-vl:2b"):
                transcribe_pdf_page(one_page_pdf(), "invoice", "qwen3-vl:2b")

if __name__ == "__main__":
    unittest.main()
