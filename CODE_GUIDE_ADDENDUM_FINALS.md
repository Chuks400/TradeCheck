## 11. Competition-Final Improvements

The competition-final improvements are integrated into the `main` branch, introducing multi-line textile document reconciliation, page-level PDF extraction checks and improved OCR reliability.

### Multi-Line Item Reconciliation

- `line_items.py` supports recognised English and Chinese table headings and delimited product rows.
- Products are matched using SKU, style, size, colour, HS code and description rather than row position.
- Validation covers quantities, unit prices, line amounts, cartons and weights.
- Arithmetic checks compare individual line amounts and document totals.
- Missing rows, duplicate identifiers, unreadable cells and ambiguous matches are flagged for manual review.

Complex tables, merged cells and wrapped rows may require manual review.

### Page-Level PDF Processing

- `pdf_review.py` evaluates individual PDF pages to identify scanned and image-based content.
- Qwen3-VL provides local vision OCR through Ollama.
- Windows OCR independently cross-checks local AI extraction.
- Google Gemini provides optional cloud OCR and is disabled by default.
- Scanned document processing is limited to two distinct pages per review.
- Unreadable pages, OCR failures and unresolved extraction discrepancies generate review findings.
- The `ocr.page_coverage` JSON object records page-level extraction methods and coverage.
- Extraction time is recorded separately from other backend operations.

Gemini requires an API key and explicit activation for each review. The setting returns to OFF after processing.

### Additional Test Cases

| File or Scenario | Coverage |
|---|---|
| `multi_line_textile` | Clean four-product textile shipment |
| `multi_line_textile_error` | Quantity and line amount discrepancies |
| `tests/test_line_items.py` | Table parsing, product matching and missing data |
| `tests/test_multiline_api.py` | End-to-end API validation |
| `tests/test_pdf_review.py` | Scanned pages, OCR failures and review classification |

All test documents are synthetic. Validation against independently sourced commercial textile documents remains future work.
