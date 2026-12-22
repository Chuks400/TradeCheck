# TradeCheck Lab — AI-Assisted Trade Document Review (MVP v0.3)

**Student competition prototype for Topic 2: AI-Enabled Optimization of International Supply Chain Business Processes.**

TradeCheck checks one **commercial invoice** against one **packing list** before they are issued, and can optionally compare a **draft bill of lading**, **draft certificate of origin** and **draft customs declaration**. It flags differences in quantities, weights, countries of origin, invoice identifiers, and missing key fields. A lightweight NLP similarity model checks whether the two product descriptions appear similar enough or need human review. Results appear in a browser with red/amber/green triage, an issue list, and an exportable comparison report.

> **Important:** All included sample documents are **fictional** and NOT Shenzhou International's actual shipping documents. The system is a first prototype, not a deployed product or customs-compliance decision tool.

## Project Background

TradeCheck Lab was developed as part of the International Supply Chain Competition under **Topic 2: AI-Enabled Optimization of International Supply Chain Business Processes**.

The research explores how artificial intelligence can support document verification, reduce repetitive manual work and improve information consistency across international trade processes.

Shenzhou International serves as the company's case study context. The sample documents included in this project are fictional and do not contain confidential company information.

## Current scanned-document workflow

- **Local Qwen3-VL:** Install and run `qwen3-vl:2b-instruct` in Ollama. On the upload screen, select local image OCR; scanned PDF pages are rendered locally and processed on your computer. The separate text-only `qwen2.5:3b` model is not an image OCR model.
- **Gemini:** Independent, OFF-by-default upload-only switch. It is reset OFF after every run. A Gemini request is a **cloud transmission** of the selected PDF page; do not enable it for private data without authorisation. The key can be configured with `py configure_gemini.py` and is stored for the current Windows user using DPAPI; never paste it into source control.
- **Safety:** At most two distinct scanned pages per review across both OCR providers; a provider stops after its first failure. Deterministic invoice/packing checks decide status. Missing document fields, uncertain table alignment, an OCR failure, or unresolved cross-OCR disagreement stay red/amber.
- **Review targeting:** Qwen results are compared with Windows' built-in independent OCR. The JSON page coverage records which specific labels/cells lack corroboration so a reviewer can start there. Matching cells are **not automatic verification**; missing rows or other omissions still require original-document review.

## How to run (Windows)

1. Install [Python 3.10+](https://www.python.org/downloads/) if needed (check **Add Python to PATH** when installing).
2. Extract the zip file.
3. Double-click **`start_windows.bat`**. It installs the dependencies and starts the application.
4. If it does not open automatically, visit **http://127.0.0.1:8765** in your browser.
5. Select **Try demo documents → Quantity mismatch → Run document checks**.
6. Click **Upload your PDFs** for selectable-text or scanned PDFs; scanned pages require an enabled vision OCR provider.
7. Press `Ctrl+C` in the command window to close the server.

The app serves on `127.0.0.1` (your own computer). Local Qwen/Ollama does not upload content to external model providers; **explicitly enabling Gemini sends selected page data to Google's cloud API**.

## How to run (Mac / Linux)

```bash
cd tradecheck_mvp
python3 -m pip install -r requirements.txt
python3 app.py --open
```

## What it checks

- **Extraction:** Read selectable text from PDFs using PyMuPDF; optionally transcribe image-heavy or scanned pages with local Qwen3-VL/Ollama or separately opted-in cloud Gemini.
- **Normalisation:** Standardise invoice IDs, decimal numbers and a small set of country names.
- **Document comparison:** Match invoice number, PO reference, quantity, cartons, gross/net weight, origin, HS number, consignee, currency, delivery terms and product description.
- **Basic rules:** Check invoice total = quantity × unit price and gross weight >= net weight.
- **Completeness:** Flag missing required fields.
- **Triage:** Red = clear mismatch or invalid field; amber = needs human interpretation or could not be read; green = none of the implemented checks detected an issue.
- **Optional draft documents:** Detect shared-field inconsistencies in bills of lading, certificates of origin and customs declarations; these are advisory comparisons, not legal checks.
- **Exports:** Download JSON review record or a CSV of comparison results, including optional draft comparisons.

### Is it AI?

TradeCheck has three complementary layers:

- **Deterministic checks** compare numbers, dates, references and documents. These remain the decision layer.
- **Basic NLP** uses character n-gram TF-IDF for similar product descriptions.
- **Optional local LLM** via Ollama extracts candidate fields from less familiar text layouts. It does **not** decide whether trade documents are legally valid. Suggested values are only used if they can be found in the source text, and every result needs human confirmation.

Without Ollama the original rule-based/NLP prototype still works. With Ollama installed, the system uses a real local language model, not an API simulation. **LLM tests in CI use mocks**; the separate live smoke test invokes the actual downloaded model on your own machine.

No customs rulings, legal approvals or document issuance are included. Gemini OCR is optional cloud processing, not an approval mechanism. Multi-line parsing currently supports recognizable delimited tables only; unfamiliar layouts and wrapped/merged cells require human review.

## Sample test cases

The `samples/` folder contains **14 simulated PDFs** (7 invoice/packing-list pairs):

| Scenario | Expected outcome |
|---|---|
| clean | GREEN |
| quantity_error | RED: quantity mismatch |
| invoice_error | RED: invoice ID mismatch |
| origin_error | RED: origin discrepancy |
| multiple_errors | RED: multiple mismatches and weight problem |
| description_review | AMBER: product description may need human review |
| bad_invoice_total | RED: wrong invoice calculation |

To regenerate them: `python make_samples.py`.



## Set up a real local LLM (optional — Windows)

1. Install **Ollama** from [ollama.com/download](https://ollama.com/download). Open the Ollama application.
2. Open PowerShell and download the model once:

   ```powershell
   ollama pull qwen2.5:3b
   ollama list
   ```

   Qwen2.5 3B is approximately **1.9 GB** to download. It runs locally; slower PCs may take longer to process each document.
3. Start TradeCheck normally using `start_windows.bat` or `python app.py --open`.
4. Check **Use local LLM for field extraction** in the document-review screen. Keep model name `qwen2.5:3b`.
5. Try **Correct documents** with **Incorrect carton count on bill of lading** under the optional extended test, then click **Run document checks**.
6. Read the LLM status above the results. **LOCAL LLM ACTIVE** confirms that the local model ran. **LLM UNAVAILABLE** means it did not run and deterministic checks were used instead.

For an automated four-document **real LLM** smoke test, run from the project folder:

```powershell
python llm_live_smoke.py
```

This test runs the model against four **fictional** documents and checks for two seeded discrepancies. It is **not** evidence of accuracy on independent company documents. Do not report its measurements as real-world human time savings.

### Privacy and limitations

The Python backend sends document text to **127.0.0.1:11434** (the local Ollama process) only when you enable the LLM. It does not use a paid API key or upload document text to a remote LLM provider. The text-only LLM cannot OCR images, but the separate Qwen3-VL local vision workflow supports scanned/image-dominant PDF pages. Model-suggested field values must appear in the source text, but this does not guarantee they were extracted from the correct section or that the resulting documents are compliant. An employee must always verify the original documents.


## Optional draft-document checks (v0.2)

Under **Try demo documents**, choose an additional fictional scenario to test a correct draft bundle, a wrong carton count on the bill of lading, an incorrect origin in the draft certificate, or a customs declaration with a wrong HS code, different delivery terms, or a declaration date after the export date. The original seven invoice/packing list PDF examples remain unchanged. The optional demo drafts are **generated as fictional labelled text** inside `extended_review.py`.

Under **Upload your PDFs**, the bill of lading, certificate and customs declaration are optional. They must be text-based PDFs whose fields appear as `Label: value` lines; `samples/declaration_draft.pdf` is a fictional example with Chinese labels. The engine compares fields present in both documents; it does **not** decide certificate authenticity, tariff eligibility, final origin, or legal compliance. HS codes are compared on the first six digits only, and an unknown field or unusual layout (such as a real declaration printed as a colon-free table) is flagged for manual review rather than silently approved.

## Measured competition experiment

The [evaluation guide](evaluation/README.md) includes a blank CSV template and a small script for calculating manual vs TradeCheck review times, precision, recall and F1 from **actual observations**. Include upload and human follow-up time in the TradeCheck stopwatch measurement. Internal `processing_ms` is only code time, not a complete workflow measure. Do not report the synthetic examples as real-world accuracy or proof of Shenzhou's internal error rates.

## How to verify the system

From the project folder:

```bash
python -m unittest discover -s tests -v
```

Review **the same 7 document pairs** manually and record who spotted which known errors. Record time taken separately for a fair manual-versus-prototype evaluation. Do **not** invent time savings or error-detection performance. `processing_ms` measures code execution only and **is not** the time saved by human reviewers.

## Scope and known limitations

- **Multi-line table scope:** structured product tables with recognised headers and readable rows are supported; arbitrary supplier layouts, wrapped rows and ambiguous tables require manual review.
- **Scanned PDF scope:** local Qwen3-VL or separately enabled Gemini can process up to two scanned pages in a review, including mixed text/scanned PDFs. Unreadable, uncertain, or uncorroborated pages require review.
- **Template-aware parser:** the sample PDF format is supported; arbitrary real-world layouts need expanded extraction and evaluation.
- **Optional drafts:** Basic field comparisons only; no authenticated documents or binding legal rulings.
- **Declaration scope:** The draft declaration is compared on shared fields, declaration date vs export date, and the first six HS digits. Statutory units, packaging codes, customs release and duty calculation are outside the tested MVP.
- **No customs rules:** HS classification, origin eligibility, tariffs, expiring certificates and document issuance are outside the tested MVP.
- **No live integrations:** the project does not connect to Shenzhou, its customers, banks, customs, or carriers.
- **No proof of Shenzhou's internal deficiency:** the public company data supports why export operations matter, not that Shenzhou has a high document-error rate.
- **Results are advisory:** a GREEN outcome means no **implemented** check detected a problem, not that documents are compliant.

## Competition-final reliability work (in progress)

The finals feedback identified two priorities: improve extraction/review of scanned and multi-line textile export documents, and make sure incomplete extraction is never presented as a clean approval.

Current reliability features:
- Missing required invoice or packing-list fields remain RED.
- Explicit `[UNREADABLE]` markers from a vision transcription produce an AMBER human-review finding.
- A conservative multi-line textile table parser recognises structured rows with explicit headers, matches style/SKU plus size and colour, and compares rows even when their order differs.
- Unmatched product lines are RED; ambiguous duplicate matching keys, malformed rows, and unreadable cells are AMBER. It never pairs products by row position.
- The report exposes extracted product rows and line-level reconciliation in both JSON and the browser UI.
- Two fictional multi-line textile demo cases are available: a clean reordered four-product shipment and a case with an intentionally wrong quantity and line amount.
- The JSON result includes an `extraction_quality` object showing required-field completeness and unreadable markers.
- Optional Gemini PDF vision transcription is available only for uploaded PDFs and only when explicitly enabled. Use `py configure_gemini.py` for Windows DPAPI key storage; a process environment key is an optional alternative. Check applicable API data policies and never submit confidential shipment documents without authorisation.
- Any document transcribed by Gemini receives a mandatory human-review finding. This is an OCR assist, not an approval decision.

To configure the optional Gemini key privately: run `py configure_gemini.py` in PowerShell. It verifies key/model availability without consuming generation quota and leaves the Gemini OCR switch OFF.

Use fictional or public test documents for the competition demonstration. Do not commit API keys. Multi-line textile regression and synthetic scanned tests are implemented. They remain limited to recognised layouts and are not evidence of real-company accuracy.

## Code guide

For a step-by-step explanation of the architecture, source files, review pipeline, JSON output, optional local LLM, setup, tests and research limitations, see the [TradeCheck Code Guide](CODE_GUIDE.md).

## Files

- `app.py` – local HTTP server with JSON review endpoint.
- `engine.py` – extraction, parsing, field comparison, NLP similarity and validation.
- `make_samples.py` – reproducible fictional invoice/packing-list generator.
- `web/` – responsive user interface.
- `samples/` – 14 sample PDFs.
- `extended_review.py` – optional draft-document checks and fictional demo draft data.
- `llm_review.py` – optional local Ollama field extraction and rule-engine fallback.
- `llm_live_smoke.py` – command-line test against a real locally installed model.
- `evaluation/` – blank worksheet and scoring script for observed manual-versus-tool results.
- `tests/` – automated checks.
- `research_context.md` – verified figures from supplied Shenzhou reports.

This prototype is meant to support a focused **pre-issuance invoice vs packing-list** competition experiment, not all trade-document processing at once.

## Competition-final development work

See [CODE_GUIDE_ADDENDUM_FINALS.md](CODE_GUIDE_ADDENDUM_FINALS.md) for the implementation of multi-line textile item checks, page-level scanned-PDF coverage, OCR safeguards and current limitations. These changes are included in this version.

### Local Qwen3-VL vision OCR

The upload workflow includes an opt-in local Qwen3-VL vision OCR path through Ollama. It renders scanned PDF pages to JPEG locally and sends image bytes only to the local Ollama chat endpoint. Gemini remains a separate cloud opt-in. Both vision paths share a maximum of two processed pages per review. A local vision failure is not silently accepted; the affected page remains unreadable and is routed for review. Successfully transcribed local pages are fed into the existing deterministic comparison engine. Windows built-in OCR independently reads the page pixels (English recognition pack required); only exact line-wise agreement, normalising whitespace but retaining case, row order, punctuation and every table delimiter, clears the local OCR coverage flag. Disagreement, missing independent OCR, unreadable cells and incomplete output remain amber or red. This conservative agreement check is not proof of correctness. Each vision provider stops on its first error; an independently opted-in provider can continue within the shared two-page budget. This does not guarantee extraction accuracy: verify against independent scanned textile documents before making performance claims.

Default vision model: `qwen3-vl:2b-instruct` (approximately 1.9 GB). Install with `ollama pull qwen3-vl:2b-instruct`. The generic 2B tag may refer to a thinking variant that exhausts the output budget before transcription. Truncated or empty replies are rejected. The Ollama model library states Qwen3-VL requires Ollama 0.12.7 or newer and supports image input. If model download is blocked by network/proxy DNS, resolve connectivity before claiming local vision is ready.

The Gemini switch is a one-run upload-only opt-in. Clicking it outside the upload tab takes the user to the upload workflow; it returns to OFF after each run.


### Measured synthetic Qwen3-VL scanned holdout (2026-12-05)

- Run `py -m evaluation.scanned_holdout --write-fixtures` to recreate five **fictional** independent holdout invoice/packing-list pairs, including image-only scanned pages, missing fields, quantity mismatch and mixed native/scanned pages.
- The unassisted native-text baseline (`py -m evaluation.scanned_holdout`) scored **325/325 exact** field/row values, **5/5 correct triage**, **0 false greens**. See `results/scanned_holdout_baseline.json`.
- The actual Windows **CPU-only** Qwen3-VL 2B Instruct image run (`py -m evaluation.scanned_holdout --live`) scored **318/325 exact** values (**97.8%**), **4/5 correct triage**, **0 false greens** in five completed cases; backend per-case extraction was **51?106 seconds**. Its clean scanned case was conservatively **AMBER**, not green, because Windows OCR disagreed. The original evidence is `results/scanned_holdout_live.json`; **do not replace these measured live scores** with replay scores.
- After a separate deterministic parser fix for collapsed blank price cells, replaying the **same saved Qwen transcripts without any model calls** (`py -m evaluation.replay_scanned_holdout`) recovered **324/325 exact** values (**99.7%**), still **4/5 correct triage**, **0 false greens**. The remaining ambiguous line amount was intentionally not guessed; `results/scanned_holdout_postprocessed.json` documents this as *offline rule-only postprocessing*, not a new live inference experiment.
- The extra `py -m evaluation.replay_independent_evidence` checks the already-saved clean scanned case against built-in Windows OCR with **zero LLM/cloud requests**. It found textual support for **60 of 65 examined candidate label/cell values** and isolated five unconfirmed candidates (invoice/PO identifiers plus a carton cell). The case **remains AMBER** because exact field matches cannot detect omitted rows or certify accuracy. See `results/scanned_h01_independent_evidence.json`.
- Run `py -m unittest discover -s tests` for the **101 passing automated tests** (at the time of this report).

**Limits:** These are synthetic evaluations with a tiny sample, not industry-calibrated error rates or evidence of real Shenzhou International deployment. This benchmark does not measure end-to-end human review time, and all ambiguous real documents must be manually confirmed.

## Potential Applications

- International trade document verification.
- Export and import operations.
- Supply chain process optimization.
- Logistics document review.
- Manufacturing export documentation.
- Freight forwarding operations.
- AI-assisted business process automation.
- Supply chain management research.

## Research Purpose

TradeCheck Lab explores the practical application of artificial intelligence in international supply chain management, with the goal of improving document review efficiency, information consistency and decision support while maintaining appropriate human oversight.

## Operating cost study

See [the operating cost study](results/operating_cost_study/README.md) for benchmark measurements and cost assumptions.
