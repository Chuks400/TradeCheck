"""Regression tests for conservative multi-line textile document parsing."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import review_texts
from line_items import extract_line_items, compare_line_items
from engine import compare_values, description_similarity

INVOICE = """Invoice No: TX-100
Invoice Date: 2026-11-18
Country of Origin: China
Style No | Description | Size | Colour | Quantity (pcs) | Unit Price | Amount
TS100 | Cotton T-shirt | M | Navy | 1000 | 4.50 | 4500.00
TS100 | Cotton T-shirt | L | Navy | 800 | 4.50 | 3600.00
HD200 | Cotton Hoodie | M | Grey | 300 | 12.00 | 3600.00
Total Quantity: 2100
Cartons: 42
"""

PACKING = """Invoice No: TX-100
Country of Origin: China
Style No | Description | Size | Colour | Quantity (pcs) | Cartons | Gross Weight (kg)
TS100 | Cotton T-shirt | M | Navy | 1000 | 20 | 340
TS100 | Cotton T-shirt | L | Navy | 800 | 16 | 280
HD200 | Cotton Hoodie | M | Grey | 300 | 6 | 150
Total Quantity: 2100
Cartons: 42
Gross Weight (kg): 770
"""


class MultiLineItemTests(unittest.TestCase):
    def test_extracts_three_textile_product_rows(self):
        inv = extract_line_items(INVOICE, "invoice")
        pack = extract_line_items(PACKING, "packing")
        self.assertEqual(3, len(inv["items"]))
        self.assertEqual(3, len(pack["items"]))
        self.assertEqual("TS100", inv["items"][0]["sku"])
        self.assertEqual("Navy", inv["items"][1]["color"])
        self.assertEqual("340", pack["items"][0]["gross_kg"])

    def test_gross_and_net_weight_headers_and_row_rule(self):
        pack = PACKING.replace("Gross Weight (kg)\n", "Gross Weight (kg) | Net Weight (kg)\n")
        pack = pack.replace("| 20 | 340", "| 20 | 340 | 350").replace("| 16 | 280", "| 16 | 280 | 260").replace("| 6 | 150", "| 6 | 150 | 140")
        parsed = extract_line_items(pack, "packing")
        self.assertEqual("350", parsed["items"][0]["net_kg"])
        result = compare_line_items(extract_line_items(INVOICE, "invoice"), parsed, compare_values, description_similarity)
        self.assertTrue(any(i["code"] == "LINE_ITEM_WEIGHT_RULE" for i in result["issues"]))


    def test_matches_same_style_by_size_and_colour_not_row_position(self):
        reordered = PACKING.replace(
            "TS100 | Cotton T-shirt | M | Navy | 1000 | 20 | 340\n"
            "TS100 | Cotton T-shirt | L | Navy | 800 | 16 | 280\n",
            "TS100 | Cotton T-shirt | L | Navy | 800 | 16 | 280\n"
            "TS100 | Cotton T-shirt | M | Navy | 1000 | 20 | 340\n"
        )
        inv = extract_line_items(INVOICE, "invoice")
        pack = extract_line_items(reordered, "packing")
        result = compare_line_items(inv, pack, compare_values, description_similarity)
        self.assertEqual(3, result["summary"]["matched_rows"])
        self.assertFalse(any(i["code"] == "LINE_ITEM_MISSING_FROM_OTHER_DOCUMENT"
                             for i in result["issues"]))

    def test_quantity_mismatch_is_red_on_the_specific_product_line(self):
        packing = PACKING.replace("HD200 | Cotton Hoodie | M | Grey | 300",
                                  "HD200 | Cotton Hoodie | M | Grey | 250")
        result = review_texts(INVOICE, packing)
        self.assertEqual("red", result["status"])
        self.assertTrue(any(i["code"] == "LINE_ITEM_FIELD_MISMATCH"
                            and i["field"] == "quantity" for i in result["issues"]))

    def test_ambiguous_duplicate_description_is_not_matched_by_row_order(self):
        inv = """Style No | Description | Quantity
X1 | Cotton Tee | 100
X2 | Cotton Tee | 200
"""
        pack = """Style No | Description | Quantity
X9 | Cotton Tee | 100
X8 | Cotton Tee | 200
"""
        left, right = extract_line_items(inv, "invoice"), extract_line_items(pack, "packing")
        result = compare_line_items(left, right, compare_values, description_similarity)
        self.assertTrue(any(i["code"] == "LINE_ITEM_MATCH_AMBIGUOUS"
                            for i in result["issues"]))

    def test_unmatched_product_is_red(self):
        pack = PACKING.replace("HD200 | Cotton Hoodie | M | Grey | 300 | 6 | 150\n", "")
        result = review_texts(INVOICE, pack)
        self.assertEqual("red", result["status"])
        self.assertTrue(any(i["code"] == "LINE_ITEM_MISSING_FROM_OTHER_DOCUMENT"
                            for i in result["issues"]))

    def test_non_table_document_is_not_falsely_called_multi_line(self):
        result = extract_line_items("Description of Goods: T-shirts\nQuantity: 100", "invoice")
        self.assertFalse(result["table_detected"])
        self.assertEqual([], result["items"])

    def test_collapsed_blank_unit_price_preserves_identity_and_requires_review(self):
        text = """Style No | Description | Size | Colour | Quantity (pcs) | Unit Price | Amount
KN-A7 | Rib cotton vest | M | Blue | 80 | 5.50 | 440.00
WV-B4 | Linen blend shirt | L | Sand | 120 | 870.00
FL-C9 | Fleece pullover | S | Black | 45 | 12.80 | 576.00
Total Quantity: 245
"""
        parsed = extract_line_items(text, "invoice")
        self.assertEqual(3, len(parsed["items"]))
        row = parsed["items"][1]
        self.assertEqual("WV-B4", row["sku"])
        self.assertEqual("120", row["quantity"])
        self.assertIsNone(row["unit_price"])
        self.assertIsNone(row["line_total"])
        self.assertTrue(any(i["code"] == "LINE_ITEM_PRICE_AMOUNT_ALIGNMENT_UNCERTAIN" for i in parsed["issues"]))

    def test_short_row_does_not_guess_when_quantity_not_at_stable_position(self):
        text = """Style No | Description | Quantity | Unit Price | Amount
KN-A7 | Rib vest | 80 | 440.00
"""
        parsed = extract_line_items(text, "invoice")
        self.assertEqual(0, parsed["parsed_rows"])
        self.assertTrue(any(i["code"] == "LINE_ITEM_ROW_UNPARSED" for i in parsed["issues"]))

    def test_missing_required_row_cell_requires_review(self):
        text = """Style No | Description | Quantity
X1 | [UNREADABLE] | 100
"""
        result = extract_line_items(text, "invoice")
        self.assertTrue(any(i["code"] == "LINE_ITEM_UNREADABLE_CELL"
                            for i in result["issues"]))


if __name__ == "__main__":
    unittest.main()
