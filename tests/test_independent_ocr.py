"""Independent OCR agreement must not hide missing or moved values."""
import unittest
from independent_ocr import transcripts_agree, inspect_field_evidence

class IndependentOCRTests(unittest.TestCase):
    def test_field_evidence_is_specific_without_overriding_page_gate(self):
        ai = ("Invoice No: TX-H01-A7\n"
              "Currency: USD\n"
              "Style No | Description | Size | Colour | Quantity (pcs) | Unit Price | Amount\n"
              "KN-A7 | Rib cotton vest | M | Blue | 80 | 5.50 | 440.00")
        ocr = ("Invoice No: TX-HOI -A7\n"
               "Currency: USD\n"
               "KN-A7 1 Rib cotton vest I M I Blue | 80 | 5.50 | 440.00")
        evidence = inspect_field_evidence(ai, ocr)
        self.assertIn("Invoice No", evidence["unconfirmed_fields"])
        self.assertGreater(evidence["supported_values"], 5)
        self.assertFalse(transcripts_agree(ai, ocr))

    def test_whitespace_only_is_ignored(self):
        self.assertTrue(transcripts_agree("SKU | Qty | Price\nAB7 | 5 | 4.50", "SKU|Qty|Price\nAB7  |  5  | 4.50"))

    def test_shifted_empty_cell_is_not_accepted(self):
        self.assertFalse(transcripts_agree("SKU | Qty | Price\nAB7 | 5 | ", "SKU | Qty | Price\nAB7 | | 5"))

    def test_missing_decimal_or_digit_is_not_accepted(self):
        self.assertFalse(transcripts_agree("AB7 | 5 | 4.50", "AB7 | 5 | 450"))

    def test_row_order_and_identifier_case_are_preserved(self):
        self.assertFalse(transcripts_agree("AB7 | 5\nAB8 | 6", "AB8 | 6\nAB7 | 5"))
        self.assertFalse(transcripts_agree("AB7 | 5", "Ab7 | 5"))

    def test_unreadable_and_empty_never_agree(self):
        self.assertFalse(transcripts_agree("[UNREADABLE]", "[UNREADABLE]"))
        self.assertFalse(transcripts_agree("", ""))
