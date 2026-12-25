# TradeCheck Code Guide

**Project:** TradeCheck Lab — AI-Assisted Trade Document Verification  
**Version:** MVP v0.3  
**Repository:** [Chuks400/TradeCheck](https://github.com/Chuks400/TradeCheck)

This guide covers the system architecture, source code, document processing pipeline, API output and testing procedures.

## 1. System Overview

TradeCheck performs pre-issuance consistency checks across international trade documents.

**Required documents:**

- Commercial invoice
- Packing list

**Optional documents:**

- Draft bill of lading
- Draft certificate of origin
- Draft customs declaration

The system supports native PDF extraction, scanned document OCR, multi-line product reconciliation, NLP-based description comparison and deterministic validation.

## 2. System Architecture

```text
Browser Interface (web/)
        |
        v
Local HTTP Server (app.py)
        |
        +-- Sample documents
        +-- PDF uploads
        +-- Pasted document text
        |
        v
Document Extraction
        |
        +-- Native PDF text (PyMuPDF)
        +-- Local vision OCR (Qwen3-VL)
        +-- Independent Windows OCR
        +-- Optional Gemini OCR
        |
        v
Optional LLM Field Extraction
        |
        v
Parsing and Normalisation
        |
        +-- Document-level fields
        +-- Multi-line product records
        |
        v
Deterministic Validation
        |
        +-- Invoice / packing list
        +-- Supporting documents
        +-- Extraction quality checks
        |
        v
Structured JSON Report
        |
        v
Browser Results / JSON / CSV Export
```

AI models assist with extraction. The deterministic engine controls document comparisons and review classification.

## 3. Source Code Structure

| File or Directory | Responsibility |
|---|---|
| `app.py` | HTTP server, API endpoints and request handling |
| `engine.py` | Field extraction, normalisation, NLP and validation |
| `line_items.py` | Multi-line product parsing and reconciliation |
| `pdf_review.py` | Page-level PDF processing and OCR coverage |
| `extended_review.py` | Supporting trade document comparisons |
| `llm_review.py` | Local LLM integration and extraction safeguards |
| `llm_live_smoke.py` | Live local model testing |
| `configure_gemini.py` | Gemini API credential configuration |
| `make_samples.py` | Synthetic PDF generation |
| `web/index.html` | User interface structure |
| `web/app.js` | Frontend interactions and API communication |
| `web/style.css` | Interface styling |
| `samples/` | Synthetic trade documents |
| `tests/` | Automated tests |
| `evaluation/` | Evaluation scripts and measurement templates |
| `results/` | Experimental results |
| `external_unece_test/` | Published UNECE example evaluation |
| `research_context.md` | Shenzhou International case-study context |
| `requirements.txt` | Python dependencies |

### Main Function Entry Points

| Function | Purpose |
|---|---|
| `Handler.do_POST()` | Processes API review requests |
| `extract_pdf_text()` | Extracts native PDF text |
| `parse_fields()` | Identifies supported document fields |
| `review_texts()` | Performs core document validation |
| `review_bundle_texts()` | Reviews optional supporting documents |
| `review_with_local_llm()` | Performs optional LLM-assisted extraction |
| `generate()` | Generates synthetic sample PDFs |
| `score()` | Calculates evaluation metrics |

## 4. Document Validation

### Core Fields

| Category | Fields |
|---|---|
| Document References | Invoice number, invoice date, purchase order |
| Trading Parties | Exporter, consignee |
| Product Information | Description, SKU, size, colour, HS code |
| Shipment Information | Quantity, cartons, gross weight, net weight |
| Financial Information | Unit price, line amount, invoice total, currency |
| Trade Information | Country of origin, delivery terms |

Required fields are defined in `REQUIRED` within `engine.py`.

Product descriptions are compared using character n-gram TF-IDF, with a text-similarity fallback when scikit-learn is unavailable.

### Validation Rules

- Positive and valid numeric values.
- Gross weight greater than or equal to net weight.
- Quantity multiplied by unit price equals the corresponding amount within the configured tolerance.
- Consistent document references and shipment information.
- Recognisable and valid document dates.
- Missing required fields and unreadable content detection.

Unit normalisation supports selected aliases for kilograms, pounds, pieces, cartons and dozens.

### Supporting Documents

| Document | Internal Key | Validation Scope |
|---|---|---|
| Bill of Lading | `bol` | References, consignee, quantities, cartons and weights |
| Certificate of Origin | `coo` | References, product description, origin and quantity |
| Customs Declaration | `decl` | HS code, shipment information, value, currency and terms |

The customs declaration parser supports recognised Chinese labels. HS codes are compared using the first six digits, and declaration dates are checked against export dates.

## 5. AI Integration

### Local Vision OCR

Qwen3-VL processes scanned PDF pages through Ollama.

```bash
ollama pull qwen3-vl:2b-instruct
```

The extracted content is cross-checked using independent Windows OCR. Unresolved differences and incomplete extraction are flagged for review.

Processing is limited to two distinct scanned pages per review across enabled OCR providers.

### Local Text Extraction

Qwen2.5 provides optional field extraction for less familiar document layouts.

```bash
ollama pull qwen2.5:3b
```

Ollama endpoint:

`http://127.0.0.1:11434/api/chat`

The extraction workflow:

1. Request candidate field values in structured JSON.
2. Verify that suggested values appear in the source text.
3. Populate fields missing from deterministic parsing.
4. Reject selected implausible field assignments.
5. Run the standard validation engine.

Existing parsed values are not overwritten. Findings dependent on LLM-supplied values are referred for human review.

If Ollama is unavailable, the application falls back to rule-based processing.

### Optional Gemini OCR

Configure Gemini credentials on Windows:

```powershell
py configure_gemini.py
```

Gemini is disabled by default and requires explicit activation for each review. Selected page data is transmitted to Google's cloud API when enabled.

The setting resets to OFF after processing.

## 6. JSON Report Structure

| JSON Field | Description |
|---|---|
| `status` | Overall review classification |
| `summary.checks` | Number of checks performed |
| `summary.passed` | Number of successful checks |
| `summary.flags` | Total findings |
| `summary.critical` | Critical findings |
| `summary.review` | Human-review findings |
| `summary.processing_ms` | Backend processing time |
| `invoice_fields` | Extracted invoice values |
| `packing_fields` | Extracted packing list values |
| `comparisons` | Document field comparisons |
| `issues` | Issue codes, severity, details and recommended actions |
| `extra_fields` | Supporting document values |
| `extra_comparisons` | Supporting document comparisons |
| `llm` | Model configuration, execution status and warnings |
| `field_sources` | Fields supplied through LLM extraction |
| `extraction_quality` | Required-field completeness and unreadable content |
| `ocr.page_coverage` | Page-level extraction information |
| `limitations` | Applicable review limitations |
| `metadata` | Input and source information |

### Review Classification

| Status | Meaning |
|---|---|
| RED | Critical discrepancy, invalid value or missing required field |
| AMBER | Uncertain extraction or information requiring human review |
| GREEN | No issues detected by the implemented checks |

## 7. Running the Application

### Windows

```powershell
py -m pip install -r requirements.txt
py app.py --open
```

Alternatively:

```powershell
.\start_windows.bat
```

### macOS / Linux

```bash
python3 -m pip install -r requirements.txt
python3 app.py --open
```

Default application address:

`http://127.0.0.1:8765`

To use an alternative port:

```powershell
py app.py --port 8766 --open
```

## 8. Testing

### Automated Tests

```powershell
py -m unittest discover -s tests -v
```

The test suite covers document parsing, validation, multi-line reconciliation, OCR safeguards, API integration and LLM fallback behaviour.

**Recorded result:** 101/101 tests passed.

### Generate Sample Documents

```powershell
py make_samples.py
```

### Live Local LLM Test

```powershell
py llm_live_smoke.py
```

Automated LLM tests use controlled test doubles. The live smoke test invokes the installed model through Ollama.

### External UNECE Example

```powershell
py external_unece_test/run_tradecheck.py
py external_unece_test/run_tradecheck.py --llm
```

Results:

- `external_unece_test/results/rules_only.json`
- `external_unece_test/results/llm_enabled.json`

The exercise uses labelled-text representations of a published fictional UNECE example.

## 9. Performance Evaluation

| Evaluation | Result |
|---|---:|
| Native PDF baseline | 325/325 (100%) |
| Live Qwen3-VL extraction | 318/325 (97.8%) |
| Deterministic post-processing | 324/325 (99.7%) |
| Live OCR classification | 4/5 |
| False GREEN classifications | 0 |
| Independent OCR textual support | 60/65 |

Post-processing results were obtained from saved model outputs without additional inference.

### Manual Review Evaluation

The `evaluation/measurements_template.csv` file provides the measurement structure for manual and TradeCheck-assisted document reviews.

```powershell
py evaluation/summarize.py evaluation/measurements.csv
```

The evaluation script calculates average review time, precision, recall and F1-score.

Backend processing time and complete operator review time are measured separately.

## 10. Privacy and System Limitations

- The application runs locally on `127.0.0.1`.
- Local Ollama processing does not require external AI services.
- Gemini cloud OCR is optional and disabled by default.
- Independent Windows OCR requires the appropriate recognition language pack.
- Unsupported layouts, merged cells and incomplete extraction require manual review.
- Supporting document comparisons do not constitute legal or customs approval.

The project uses synthetic documents and a published fictional UNECE example. No internal Shenzhou International shipment records were used.

## 11. Competition-Final Improvements

The competition-final improvements are integrated into the `main` branch.

### Multi-Line Item Reconciliation

- Recognition of supported English and Chinese table headings.
- Product matching by SKU, style, size, colour, HS code and description.
- Row-level quantity, price, amount, carton and weight validation.
- Detection of missing rows, duplicate identifiers and unreadable cells.
- Reconciliation of product records appearing in different row orders.

### Page-Level PDF Processing

- Individual page inspection for native text and scanned content.
- Local Qwen3-VL vision OCR.
- Independent Windows OCR cross-checking.
- Optional Gemini OCR.
- Page-level extraction coverage reporting.
- Human-review classification for incomplete or uncertain extraction.

### Additional Tests

| File or Scenario | Coverage |
|---|---|
| `multi_line_textile` | Clean four-product shipment |
| `multi_line_textile_error` | Quantity and line amount discrepancies |
| `tests/test_line_items.py` | Product parsing and reconciliation |
| `tests/test_multiline_api.py` | End-to-end API validation |
| `tests/test_pdf_review.py` | OCR processing and review classification |

## 12. Related Documentation

- [Project README](README.md)
- [Competition-Final Implementation Guide](CODE_GUIDE_ADDENDUM_FINALS.md)
- [Evaluation Guide](evaluation/README.md)
- [Research Context](research_context.md)
- [UNECE Example Guide](external_unece_test/README_START_HERE.md)
- [Operating Cost Study](results/operating_cost_study/README.md)
