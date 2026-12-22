import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from io import BytesIO

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gemini_ocr import transcribe_pdf, GeminiUnavailable


class GeminiOCRTests(unittest.TestCase):
    def test_requires_explicit_api_key(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(GeminiUnavailable):
                transcribe_pdf(b"%PDF-1.4 test", "invoice")

    def test_rejects_non_pdf(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
            with self.assertRaises(ValueError):
                transcribe_pdf(b"not a pdf", "invoice")

    def test_returns_transcription_from_gemini_response(self):
        payload = {"candidates": [{"content": {"parts": [{"text": "Invoice No: INV-1"}]}}]}
        class Response:
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self, n): return json.dumps(payload).encode("utf-8")
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key", "GEMINI_OCR_MODEL": "gemini-2.5-flash"}):
            with patch("gemini_ocr.urlopen", return_value=Response()):
                self.assertEqual("Invoice No: INV-1", transcribe_pdf(b"%PDF-1.4 test", "invoice"))


if __name__ == "__main__":
    unittest.main()
