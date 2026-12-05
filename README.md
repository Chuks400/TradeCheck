# TradeCheck Lab — AI-Assisted Trade Document Review

TradeCheck Lab is an AI-assisted document review system designed to improve the efficiency and reliability of international trade and supply chain operations.

The project addresses the challenges associated with manually reviewing trade documents, including inconsistent information, missing fields, calculation errors and differences between related shipping documents.

By combining artificial intelligence, natural language processing and rule-based validation, TradeCheck helps identify potential discrepancies before documents are finalized, allowing reviewers to focus on issues that require human attention.

## Project Background

TradeCheck Lab was developed as part of the International Supply Chain Competition under **Topic 2: AI-Enabled Optimization of International Supply Chain Business Processes**.

The research explores how artificial intelligence can support document verification, reduce repetitive manual work and improve information consistency across international trade processes.

Shenzhou International serves as the company's case study context. The sample documents included in this project are fictional and do not contain confidential company information.

## Key Features

- Automated PDF document extraction.
- Cross-document information comparison.
- Detection of missing and inconsistent information.
- Invoice calculation and weight validation.
- AI-assisted field extraction.
- Natural language processing for product description comparison.
- Risk-based document review.
- Interactive browser-based interface.
- Exportable CSV and JSON review reports.
- Local large language model integration.
- Manual and automated review performance evaluation.

## Supported Documents

| Document | Review Support |
|---|---|
| Commercial Invoice | Primary |
| Packing List | Primary |
| Bill of Lading | Optional draft review |
| Certificate of Origin | Optional draft review |
| Customs Declaration | Optional draft review |

The system compares related information across these documents to identify discrepancies before document issuance.

## Document Verification

TradeCheck reviews important trade document fields, including:

- Invoice number
- Purchase order reference
- Product description
- Product quantity
- Number of cartons
- Gross and net weight
- Country of origin
- Harmonized System (HS) code
- Consignee information
- Currency
- Delivery terms
- Unit price and invoice total

The system also performs arithmetic validation and checks for missing required information.

## System Architecture

TradeCheck combines three complementary approaches to document review.

### 1. Rule-Based Validation

The rule engine performs deterministic comparisons of numerical values, document references, dates and other structured information.

It also validates invoice calculations and identifies inconsistencies across related documents.

### 2. Natural Language Processing

Character n-gram TF-IDF is used to evaluate similarities between product descriptions.

This allows the system to identify descriptions that may refer to the same product despite differences in wording or formatting.

### 3. Large Language Model Integration

TradeCheck supports optional local large language model integration through Ollama.

The language model assists with extracting relevant information from unfamiliar document layouts. Extracted values are checked against the source document before being used by the validation engine.

The AI model supports document interpretation, while the rule-based engine remains responsible for discrepancy detection.

## Risk Classification

TradeCheck presents review results using three risk levels:

| Status | Interpretation |
|---|---|
| 🟢 GREEN | No discrepancy detected by the implemented checks |
| 🟡 AMBER | Information requires further human review |
| 🔴 RED | A discrepancy, invalid value or significant issue has been identified |

This approach helps reviewers prioritize documents that require immediate attention.

## Technologies Used

- Python
- PyMuPDF
- Scikit-learn
- TF-IDF
- Natural Language Processing
- Ollama
- Qwen2.5
- HTML
- CSS
- JavaScript
- JSON
- CSV

## Installation and Usage

### Requirements

- Python 3.10 or later
- Modern web browser
- Ollama (optional)

### Windows

Run:

```bash
start_windows.bat
```

The application installs its dependencies and starts the local server.

Open your browser and visit:

http://127.0.0.1:8765

### macOS and Linux

Install the required dependencies:

```bash
python3 -m pip install -r requirements.txt
```

Start the application:

```bash
python3 app.py --open
```

## Local AI Model Configuration

TradeCheck supports local AI-assisted document extraction through Ollama.

Install [Ollama](https://ollama.com/download) and download the supported model:

```bash
ollama pull qwen2.5:3b
```

Verify the installation:

```bash
ollama list
```

Start TradeCheck and enable **Use local LLM for field extraction** in the document review interface.

The application can also operate without the language model using its rule-based validation and NLP components.

## Sample Documents

The project includes 14 fictional PDF documents representing seven invoice and packing list scenarios.

| Test Scenario | Expected Result |
|---|---|
| Consistent documents | GREEN |
| Quantity mismatch | RED |
| Invoice number mismatch | RED |
| Country of origin discrepancy | RED |
| Multiple document discrepancies | RED |
| Product description inconsistency | AMBER |
| Incorrect invoice calculation | RED |

Additional scenarios support the review of draft bills of lading, certificates of origin and customs declarations.

To regenerate the sample documents:

```bash
python make_samples.py
```

## Research and Experimental Evaluation

The project provides an evaluation framework for comparing traditional manual document review with AI-assisted document review.

The evaluation considers:

- Document review completion time.
- Discrepancy detection accuracy.
- Correctly identified discrepancies.
- Missed discrepancies.
- False alarms.
- Precision.
- Recall.
- F1-score.
- Human intervention requirements.

Participants review the same document sets manually and using TradeCheck. Their results can then be compared to evaluate the effectiveness of AI-assisted document verification.

The evaluation framework is available in the [evaluation directory](evaluation/README.md).

Complete workflow measurements include document upload, automated processing and necessary human follow-up. Internal processing time alone does not represent total time saved.

## Software Testing

Run the automated test suite:

```bash
python -m unittest discover -s tests -v
```

To evaluate the locally installed language model:

```bash
python llm_live_smoke.py
```

The automated tests use simulated documents with known discrepancies. Local language model integration tests use mocks, while the live smoke test invokes the installed model.

These tests assess system functionality and do not establish accuracy on independent commercial documents.

## Project Structure

| File or Directory | Description |
|---|---|
| `app.py` | Application server and review endpoints |
| `engine.py` | Document extraction and validation engine |
| `extended_review.py` | Additional trade document comparisons |
| `llm_review.py` | Local AI-assisted field extraction |
| `llm_live_smoke.py` | Live language model testing |
| `make_samples.py` | Sample document generation |
| `web/` | Browser-based user interface |
| `samples/` | Simulated trade documents |
| `evaluation/` | Research evaluation framework |
| `tests/` | Automated software tests |
| `research_context.md` | Case study and research background |
| `CODE_GUIDE.md` | Technical documentation |

## Privacy and Security

TradeCheck is designed to process documents locally.

When local AI assistance is enabled, document information is processed through the Ollama service running on the user's computer.

The included sample documents are fictional and intended for research, demonstration and software testing.

Users remain responsible for protecting confidential commercial information and ensuring that uploaded documents are handled appropriately.

## Potential Applications

- International trade document verification.
- Export and import operations.
- Supply chain process optimization.
- Logistics document review.
- Manufacturing export documentation.
- Freight forwarding operations.
- AI-assisted business process automation.
- Supply chain management research.

## Current Limitations

TradeCheck is currently a research prototype rather than a production customs-compliance system.

The documented version primarily supports text-based PDFs and single-product invoice and packing list comparisons. Unfamiliar document layouts may require additional extraction methods or manual review.

Draft customs declarations are reviewed using selected shared fields, date comparisons and the first six digits of HS codes.

The system does not determine legal compliance, tariff eligibility, certificate authenticity or final customs approval.

Its findings are advisory and require appropriate human verification. Experimental results obtained using fictional documents should not be interpreted as evidence of actual company error rates.

## Future Development

- Support for scanned documents through OCR.
- Advanced multimodal AI integration.
- Multi-product and complex table extraction.
- Multilingual document processing.
- Improved support for diverse international trade document formats.
- Enhanced discrepancy detection.
- Expanded experimental evaluation using independent trade documents.
- Integration with enterprise supply chain management systems.

## Technical Documentation

For further information about the architecture, document processing workflow, validation engine, AI integration and testing procedures, see the [TradeCheck Code Guide](CODE_GUIDE.md).

## Research Purpose

TradeCheck Lab explores the practical application of artificial intelligence in international supply chain management, with the goal of improving document review efficiency, information consistency and decision support while maintaining appropriate human oversight.
