# TradeCheck Lab

**AI-Assisted Trade Document Verification | MVP v0.3**

TradeCheck is a locally hosted application for reviewing international trade documents before issuance. It combines artificial intelligence, natural language processing and rule-based validation to identify inconsistencies between commercial invoices, packing lists and supporting trade documents.

The application supports text-based and scanned PDFs, with local AI processing through Ollama and optional Google Gemini integration. Review results are presented through a browser-based dashboard with colour-coded findings, field comparisons and downloadable reports.

## Project Background

TradeCheck was developed for the **7th National Supply Chain Competition (International Track)** under Topic 2: AI-Enabled Optimization of International Supply Chain Business Processes, where the team earned **Third Place**.

The project uses Shenzhou International as its research case study, focusing on AI-assisted document verification within textile export operations.

All included sample documents are fictional and do not contain confidential company information.

## Features

- Commercial invoice and packing list reconciliation.
- Optional bill of lading, certificate of origin and customs declaration comparison.
- Native PDF text extraction using PyMuPDF.
- Local AI-powered OCR using Qwen3-VL.
- Independent OCR cross-checking using Windows OCR.
- Optional Google Gemini cloud OCR.
- Local LLM-assisted field extraction using Qwen2.5.
- Multi-line textile product reconciliation by style, SKU, size and colour.
- Product description similarity analysis using TF-IDF.
- Automated quantity, weight, pricing and document reference validation.
- Missing field and unreadable content detection.
- Red, amber and green review classification.
- Page-level extraction quality assessment.
- JSON and CSV report exports.
- Local document processing without mandatory cloud services.

## Technology Stack

| Component | Technology |
|---|---|
| Backend | Python 3.10+ |
| Frontend | HTML, CSS, JavaScript |
| PDF Processing | PyMuPDF |
| Local Vision Model | Qwen3-VL 2B Instruct |
| Local Language Model | Qwen2.5 3B |
| AI Runtime | Ollama |
| Independent OCR | Windows OCR |
| Optional Cloud OCR | Google Gemini |
| Natural Language Processing | Character n-gram TF-IDF |
| Validation | Deterministic rule engine |
| Credential Storage | Windows DPAPI |
| Automated Testing | Python unittest |
| Report Formats | JSON, CSV |

## System Architecture

The document review pipeline consists of five stages:

1. **Document Input** — Upload commercial invoices, packing lists and optional supporting documents.
2. **Document Extraction** — Extract native PDF text or process scanned pages using an enabled vision model.
3. **Data Processing** — Parse document fields, normalise values and identify product records.
4. **Validation** — Compare document fields, reconcile product lines, calculate description similarity and apply validation rules.
5. **Reporting** — Display findings, extraction quality, review status and exportable results.

The AI models assist with document extraction, while the deterministic rule engine controls the final review classification.

TradeCheck can process supported text-based documents without installing an AI model.

## Document Validation

| Validation Area | Fields and Checks |
|---|---|
| Document References | Invoice number, purchase order reference |
| Product Information | Product description, SKU, style, size, colour |
| Shipment Information | Quantity, carton count, consignee |
| Weight | Gross weight, net weight |
| Financial Information | Currency, unit price, invoice total |
| Trade Information | Country of origin, HS code, delivery terms |
| Date Validation | Declaration date and export date |
| Data Completeness | Missing fields, unreadable values, incomplete records |
| Product Reconciliation | Unmatched items, duplicate matching keys, inconsistent line amounts |

The system also validates basic document relationships, including:

- Invoice total = Quantity × Unit price
- Gross weight ≥ Net weight

### Review Classification

| Status | Description |
|---|---|
| 🟢 GREEN | No issues detected by the implemented validation checks. |
| 🟡 AMBER | Uncertain extraction, ambiguous information or human review required. |
| 🔴 RED | Document inconsistency, invalid value or missing required information detected. |

A GREEN result indicates that the implemented checks found no issues. It does not constitute customs or regulatory approval.

## Installation

### Requirements

- Python 3.10 or later
- Modern web browser
- Ollama (optional, for local AI processing)
- Windows English OCR recognition pack (for independent OCR cross-checking)

### Windows

1. Install [Python](https://www.python.org/downloads/) and enable **Add Python to PATH** during installation.
2. Download and extract the project.
3. Run `start_windows.bat`.
4. Open the application in your browser.

Application URL:

`http://127.0.0.1:8765`

The startup script installs the required Python dependencies and launches the local server.

To stop the application, press `Ctrl+C` in the terminal.

### macOS and Linux

Open a terminal in the project directory and run:

```bash
cd tradecheck_mvp
python3 -m pip install -r requirements.txt
python3 app.py --open
```

The independent Windows OCR cross-check is platform-specific.

## Usage

### Demo Documents

1. Launch TradeCheck.
2. Select **Try demo documents**.
3. Choose a test scenario.
4. Click **Run document checks**.
5. Review the findings and document comparison results.
6. Export the report as JSON or CSV if required.

### Upload Documents

1. Select **Upload your PDFs**.
2. Upload a commercial invoice and packing list.
3. Add supporting trade documents if required.
4. Enable local vision OCR for scanned documents.
5. Run the document checks.
6. Review flagged fields and product discrepancies.

## AI Model Configuration

### Local Vision OCR — Qwen3-VL

Qwen3-VL processes scanned and image-based PDF pages locally through Ollama.

Install [Ollama](https://ollama.com/download) and download the vision model:

```bash
ollama pull qwen3-vl:2b-instruct
```

Verify the installation:

```bash
ollama list
```

| Model Information | Details |
|---|---|
| Model | Qwen3-VL 2B Instruct |
| Model Tag | `qwen3-vl:2b-instruct` |
| Download Size | Approximately 1.9 GB |
| Ollama Version | 0.12.7 or newer |
| Input | Document page images |
| Processing | Local |
| API Key | Not required |

Enable local image OCR in the document upload interface before processing scanned PDFs.

Scanned pages are rendered locally and submitted to the Ollama endpoint. Extracted information is then passed to the validation engine.

Windows OCR provides an independent transcription for comparison. Unresolved differences, incomplete extraction and unreadable content are flagged for review.

The current implementation processes a maximum of two distinct scanned pages per review across enabled OCR providers. Each provider stops after its first processing failure.

### Local Text Model — Qwen2.5

Qwen2.5 provides optional field extraction for less familiar text-based document layouts.

Download the model:

```bash
ollama pull qwen2.5:3b
```

| Model Information | Details |
|---|---|
| Model | Qwen2.5 3B |
| Model Tag | `qwen2.5:3b` |
| Download Size | Approximately 1.9 GB |
| Input | Extracted document text |
| Processing | Local |
| API Key | Not required |

Start TradeCheck and enable **Use local LLM for field extraction**.

The application communicates with Ollama through:

`http://127.0.0.1:11434`

Model status is displayed in the review interface:

- **LOCAL LLM ACTIVE** — The local model completed processing.
- **LLM UNAVAILABLE** — The application continued using deterministic validation.

Model-suggested field values must be present in the extracted source text before they are accepted by the engine.

Qwen2.5 is a text model. Scanned document extraction requires the separate vision OCR workflow.

### Optional Cloud OCR — Google Gemini

Google Gemini provides an alternative OCR workflow for uploaded PDF documents.

To configure the API key on Windows, run:

```powershell
py configure_gemini.py
```

The configuration utility uses Windows DPAPI to protect the API key under the current Windows user account. A process environment key is also supported.

Gemini OCR is disabled by default and must be explicitly enabled for each review. The setting automatically returns to OFF after processing.

Unlike local Ollama processing, Gemini sends selected document page data to Google's cloud API. Documents processed through Gemini receive a mandatory human-review finding.

## Multi-Line Textile Document Reconciliation

TradeCheck supports structured textile product tables containing multiple product lines.

Products are matched using style or SKU, size and colour rather than their position in the document. This allows invoice and packing list records to be compared even when product rows appear in different orders.

The reconciliation engine identifies:

- Quantity differences between matching products.
- Incorrect product line amounts.
- Missing or unmatched product records.
- Duplicate or ambiguous product identifiers.
- Malformed rows and unreadable cells.

Extracted product records and line-level comparison results are available in the browser interface and JSON reports.

The application includes two multi-line textile demonstration scenarios: a correctly reordered four-product shipment and a shipment containing quantity and line amount discrepancies.

## Supporting Trade Documents

In addition to commercial invoices and packing lists, TradeCheck supports basic field comparisons with the following draft documents:

| Document | Supported Checks |
|---|---|
| Bill of Lading | Shared shipment references, carton count and related shipment information |
| Certificate of Origin | Country of origin and shared document fields |
| Customs Declaration | HS code, delivery terms, declaration date and shared document fields |

Optional uploaded documents currently require supported text-based layouts with labelled fields.

HS code comparisons use the first six digits. Unrecognised layouts and missing information are flagged for manual review.

A sample customs declaration with Chinese field labels is available at `samples/declaration_draft.pdf`.

## Sample Documents

The `samples/` directory contains seven fictional commercial invoice and packing list pairs for testing the core validation engine.

| Test Scenario | Expected Result |
|---|---|
| `clean` | GREEN — No detected discrepancies |
| `quantity_error` | RED — Quantity mismatch |
| `invoice_error` | RED — Invoice reference mismatch |
| `origin_error` | RED — Country of origin mismatch |
| `multiple_errors` | RED — Multiple discrepancies and weight error |
| `description_review` | AMBER — Product description requires review |
| `bad_invoice_total` | RED — Incorrect invoice calculation |

Regenerate the sample documents:

```bash
python make_samples.py
```

Additional fictional supporting-document scenarios are generated through `extended_review.py`.

## Testing

Run the automated test suite from the project directory:

```bash
python -m unittest discover -s tests -v
```

### Local LLM Smoke Test

With Ollama running and Qwen2.5 installed:

```bash
python llm_live_smoke.py
```

The smoke test processes four fictional trade documents containing two seeded discrepancies.

The automated LLM tests use mocked responses, while the smoke test invokes the installed local model.

## Performance and Evaluation

### Automated Testing

| Metric | Result |
|---|---:|
| Automated Tests | 101/101 passed |
| Synthetic Scanned Holdout Cases | 5 |
| Reference Field and Row Values | 325 |

### Document Extraction Benchmark

Evaluation conducted on 5 December 2026 using synthetic invoice and packing list documents.

| Evaluation Method | Correct Values | Extraction Accuracy | Correct Triage | False GREEN |
|---|---:|---:|---:|---:|
| Native PDF Baseline | 325/325 | 100% | 5/5 | 0 |
| Live Qwen3-VL OCR | 318/325 | 97.8% | 4/5 | 0 |
| Deterministic Post-processing | 324/325 | 99.7% | 4/5 | 0 |

The live Qwen3-VL benchmark was conducted on a Windows computer using CPU-only inference, with backend extraction taking approximately 51–106 seconds per case.

The post-processing result was obtained by applying an improved deterministic parser to saved model outputs without additional AI inference.

One clean scanned case remained AMBER because the independent Windows OCR comparison identified unresolved differences.

### Independent OCR Evaluation

| Metric | Result |
|---|---:|
| Candidate Values Examined | 65 |
| Independently Supported Values | 60 |
| Unconfirmed Values | 5 |
| Additional AI or Cloud Requests | 0 |
| Final Review Status | AMBER |

The evaluation results represent controlled synthetic experiments rather than production accuracy measurements.

### Reproducing the Benchmarks

Generate the synthetic scanned-document fixtures:

```powershell
py -m evaluation.scanned_holdout --write-fixtures
```

Run the native PDF baseline:

```powershell
py -m evaluation.scanned_holdout
```

Run the live Qwen3-VL benchmark:

```powershell
py -m evaluation.scanned_holdout --live
```

Replay saved model outputs using deterministic post-processing:

```powershell
py -m evaluation.replay_scanned_holdout
```

Run the independent OCR evidence evaluation:

```powershell
py -m evaluation.replay_independent_evidence
```

### Benchmark Results

- [Native PDF Baseline](results/scanned_holdout_baseline.json)
- [Live Qwen3-VL Evaluation](results/scanned_holdout_live.json)
- [Deterministic Post-processing Evaluation](results/scanned_holdout_postprocessed.json)
- [Independent OCR Evaluation](results/scanned_h01_independent_evidence.json)

## Manual Review Evaluation

The [evaluation guide](evaluation/README.md) provides a methodology and supporting tools for comparing manual document review with TradeCheck-assisted review.

The evaluation covers:

- Document review completion time.
- Error detection accuracy.
- Precision.
- Recall.
- F1-score.
- False-positive and false-negative findings.

End-to-end review time includes document upload, automated processing and human follow-up. The internal `processing_ms` measurement represents backend execution time only.

## Operating Cost

TradeCheck supports local AI inference without mandatory external API subscriptions.

The [Operating Cost Study](results/operating_cost_study/README.md) documents benchmark measurements and operating cost assumptions.

## Project Structure

```text
tradecheck_mvp/
├── app.py
├── engine.py
├── extended_review.py
├── llm_review.py
├── llm_live_smoke.py
├── configure_gemini.py
├── make_samples.py
├── start_windows.bat
├── requirements.txt
├── web/
├── samples/
├── tests/
├── evaluation/
├── results/
├── research_context.md
├── CODE_GUIDE.md
├── CODE_GUIDE_ADDENDUM_FINALS.md
└── README.md
```

| File or Directory | Description |
|---|---|
| `app.py` | Local HTTP server and document review endpoint |
| `engine.py` | Document extraction, parsing, comparison, NLP and validation |
| `extended_review.py` | Supporting trade document comparisons |
| `llm_review.py` | Local LLM integration and field extraction |
| `llm_live_smoke.py` | Live local model smoke test |
| `configure_gemini.py` | Gemini API key configuration |
| `make_samples.py` | Fictional PDF document generator |
| `start_windows.bat` | Windows installation and startup script |
| `requirements.txt` | Python dependencies |
| `web/` | Browser-based user interface |
| `samples/` | Fictional trade documents |
| `tests/` | Automated test suite |
| `evaluation/` | Evaluation scripts, fixtures and measurement templates |
| `results/` | Benchmark results and operating cost study |
| `research_context.md` | Company case study and research context |

## Privacy and Security

TradeCheck runs on a local HTTP server bound to `127.0.0.1`.

- Native PDF processing takes place locally.
- Local Ollama models process document content on the user's computer.
- Cloud OCR is optional and disabled by default.
- Gemini credentials are protected using Windows DPAPI when configured through the provided utility.
- Incomplete extraction and unresolved OCR disagreements are flagged for review.
- API credentials should not be committed to source control.

Confidential documents should only be submitted to external AI services with appropriate authorisation.

## Scope and Limitations

TradeCheck is a research prototype focused on pre-issuance document verification.

The current implementation supports recognised document layouts and structured product tables. Unfamiliar supplier templates, merged cells, wrapped rows and ambiguous layouts may require manual review.

Scanned document processing is limited to two distinct pages per review. Independent OCR agreement helps identify extraction inconsistencies but cannot guarantee that all document content has been captured correctly.

The application does not provide:

- Official customs clearance or regulatory approval.
- Automated tariff or duty calculation.
- Legal HS classification or origin eligibility determination.
- Document authenticity certification.
- Automated document issuance.
- Live integration with customs authorities, banks, carriers or enterprise systems.

TradeCheck has not been deployed within Shenzhou International. Its evaluation is based on fictional and synthetic test documents.

## Applications

- International trade document verification.
- Textile and manufacturing export operations.
- Import and export documentation.
- Logistics and freight forwarding.
- Supply chain process optimisation.
- AI-assisted business process automation.
- Supply chain management research.

## Documentation

| Document | Description |
|---|---|
| [Code Guide](CODE_GUIDE.md) | System architecture, source code and implementation |
| [Extended Implementation Guide](CODE_GUIDE_ADDENDUM_FINALS.md) | Multi-line reconciliation, scanned PDF processing and OCR safeguards |
| [Evaluation Guide](evaluation/README.md) | Manual and automated evaluation methodology |
| [Research Context](research_context.md) | Shenzhou International case study |
| [Operating Cost Study](results/operating_cost_study/README.md) | Performance measurements and operating cost assumptions |

## Project Recognition

**Third Place — 7th National Supply Chain Competition (International Track)**

Organised by the China Federation of Logistics & Purchasing (CFLP).

**Competition Topic:** AI-Enabled Optimization of International Supply Chain Business Processes

**Project:** TradeCheck Lab — AI-Assisted Trade Document Verification

**Team:** 2iAI

---

TradeCheck Lab | Artificial Intelligence · International Trade · Supply Chain Management
