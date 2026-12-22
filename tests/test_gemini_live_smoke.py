import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from gemini_live_smoke import build_scanned_test_pdf, score_transcript
class GeminiLiveSmokeTests(unittest.TestCase):
 def test_builder_is_image_only_pdf(self):
  import fitz
  d=fitz.open(stream=build_scanned_test_pdf(),filetype='pdf')
  self.assertEqual(1,d.page_count); self.assertEqual('',d[0].get_text().strip()); self.assertGreater(len(d[0].get_images()),0); d.close()
 def test_all_critical_values(self):
  r=score_transcript('INV-GEMINI-001 CT-100 120 4.50 540.00 PS-200 80 6.25 500.00 200 1040.00')
  self.assertTrue(r['all_critical_tokens_detected'])
 def test_missing_values_not_pass(self):
  self.assertFalse(score_transcript('INV-GEMINI-001 CT-100 120')['all_critical_tokens_detected'])
if __name__=='__main__': unittest.main()
