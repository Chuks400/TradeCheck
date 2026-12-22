"""Integration tests for multi-line textile demo scenarios exposed by the local API."""
import json
import sys
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
from threading import Thread
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import Handler


class MultiLineAPITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.url = f"http://127.0.0.1:{cls.server.server_port}/api/review"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def run_case(self, case):
        body = json.dumps({"mode": "sample", "sample": case}).encode()
        req = Request(self.url, data=body, headers={"Content-Type": "application/json"})
        with urlopen(req, timeout=5) as response:
            return json.loads(response.read())

    def test_multiline_clean_demo_has_four_matched_rows(self):
        result = self.run_case("multi_line_textile")
        self.assertEqual("green", result["status"], result["issues"])
        self.assertEqual(4, result["line_items"]["summary"]["invoice_rows"])
        self.assertEqual(4, result["line_items"]["summary"]["packing_rows"])
        self.assertEqual(4, result["line_items"]["summary"]["matched_rows"])

    def test_multiline_error_demo_flags_product_quantity_and_line_total(self):
        result = self.run_case("multi_line_textile_error")
        self.assertEqual("red", result["status"])
        codes = {issue["code"] for issue in result["issues"]}
        self.assertIn("LINE_ITEM_FIELD_MISMATCH", codes)
        self.assertIn("LINE_ITEM_CALCULATION_MISMATCH", codes)


if __name__ == "__main__":
    unittest.main()
