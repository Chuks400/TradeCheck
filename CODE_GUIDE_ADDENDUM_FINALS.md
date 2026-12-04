

## 11. Competition-final additions — development branch

The development branch `feat/finals-reliability-ocr-multiline` adds conservative multi-line textile item extraction and page-level PDF coverage checks. These changes are not yet merged into `main`.

### Multi-line item tables

- `line_items.py` recognizes a limited set of English and Chinese table headings and delimited rows. It does not infer column order from position alone.
- Rows are paired by unique SKU/style plus size/colour, then HS code plus description, then unique description. Ambiguous or duplicate keys are sent to manual review rather than paired by row order.
- Row-level checks include quantity, description, HS code, size/colour, unit price, line amount, cartons and weights when the corresponding cells are present.
- Arithmetic checks compare quantity × unit price with line amount. Document totals are compared with fully extracted row sums where units can be safely reconciled.
- Unparsed rows, empty printed numeric cells, unreadable markers, changed headers and table limits create review findings.
- The current parser expects a recognizable delimited table in extracted text. Complex visual tables, merged cells and wrapped rows may not parse; such cases need human review and further testing.

### Page-level scanned PDF handling

- `pdf_review.py` checks every page rather than only checking whether the entire PDF has some selectable text.
- Pages with no text or substantial raster imagery are treated as uncertain. Without Gemini OCR, the page receives an explicit `[UNREADABLE]` marker and an AMBER finding.
- If the user explicitly enables Gemini OCR, only uncertain pages are sent to Gemini. AI-transcribed pages always receive an AMBER human-verification finding.
- Failed OCR leaves the page unverified; it cannot silently produce GREEN.
- JSON `ocr.page_coverage` records page-level method, native character count and image-dominance flag. Extraction time is reported separately and added to backend processing time.
- Gemini is disabled by default and requires `GEMINI_API_KEY`. Free-tier provider data terms should be reviewed; use fictional/public documents only, never confidential shipment records on the free tier.

### Additional test cases

- `multi_line_textile`: four-row fictional clean textile invoice/packing-list pair.
- `multi_line_textile_error`: fictional pair with a quantity discrepancy and an invoice line-total calculation error.
- `tests/test_line_items.py`: row parsing, row reordering, ambiguous matching, missing rows and unreadable cells.
- `tests/test_multiline_api.py`: end-to-end sample API checks.
- `tests/test_pdf_review.py`: mixed native/scanned pages, OCR success, OCR failure and triage aggregation.

All multi-line examples are synthetic, not Shenzhou operational documents. The parser is not yet validated on an independently sourced real textile-export benchmark. Do not describe it as universally supporting all textile invoice layouts.
