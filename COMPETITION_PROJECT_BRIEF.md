# TradeCheck — Project Brief

**Project:** AI-Assisted Verification of International Trade Documents  
**Case Study:** Shenzhou International (申洲国际) — Textile Export Operations  
**Achievement:** Third Place, 7th National Supply Chain Competition (International Track)

## Project Overview

TradeCheck is a software prototype developed to support the verification of commercial invoices, packing lists and supporting trade documents. It combines AI-assisted document extraction, natural language processing and rule-based validation to identify discrepancies before document issuance.

Shenzhou International serves as the research case study. All test documents are synthetic and contain no confidential company information.

## System Workflow

1. Upload trade documents through the local browser interface.
2. Extract native PDF text or process scanned pages using Qwen3-VL through Ollama.
3. Extract and compare document fields and product records.
4. Validate quantities, prices, weights, cartons and document references.
5. Cross-check local AI extraction using independent Windows OCR.
6. Display discrepancies, review classifications and downloadable reports.

Google Gemini is available as an optional cloud OCR service and is disabled by default. Scanned document processing is limited to two distinct pages per review.

## Testing and Results

Evaluation was conducted on 5 December 2026 using five synthetic textile document cases.

| Evaluation | Result |
|---|---:|
| Automated tests | 101/101 passed |
| Native PDF extraction | 325/325 (100%) |
| Live Qwen3-VL extraction | 318/325 (97.8%) |
| Deterministic post-processing | 324/325 (99.7%) |
| Live OCR classification | 4/5 |
| False GREEN classifications | 0 |
| Independent OCR textual support | 60/65 values |
| Native baseline processing time | 0.048–0.076 seconds |
| Local vision processing time | 51–106 seconds |

The local vision benchmark was conducted on Windows using CPU-only inference. Post-processing results were obtained from saved model outputs without additional inference.

## Competition Feedback and Improvements

Following expert feedback, the team improved scanned document extraction, multi-line textile reconciliation, missing-field detection and independent OCR cross-checking.

Incomplete extraction and unresolved discrepancies are flagged for human review rather than classified as GREEN.

## Supporting Evidence

- [Native PDF Baseline](results/scanned_holdout_baseline.json)
- [Live Qwen3-VL Evaluation](results/scanned_holdout_live.json)
- [Post-processing Results](results/scanned_holdout_postprocessed.json)
- [Independent OCR Evidence](results/scanned_h01_independent_evidence.json)

**Development branch:** `feat/finals-reliability-ocr-multiline`

## Future Development

- Evaluation using authorised, anonymised commercial documents.
- Support for additional document layouts and complex tables.
- Measurement of end-to-end manual and AI-assisted review times.
- Further assessment of operational performance and data protection.

## Project Scope

TradeCheck remains a research prototype and has not been deployed within Shenzhou International. The reported results are based on synthetic experiments and do not establish production accuracy, commercial cost savings or regulatory compliance.
