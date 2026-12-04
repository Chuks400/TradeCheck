# TradeCheck — competition project brief (development evidence)

**Project:** AI-Assisted Verification of International Trade Documents
**Case-study context:** Textile export documentation and the supply-chain process discussed with reference to Shenzhou International (申洲国际).
**Claim boundary:** TradeCheck is an inspectable prototype, not a Shenzhou deployment, customer pilot, customs certification, or evidence that real Shenzhou data were used.

## Problem, users and proposed value

Textile export teams compare commercial invoices, packing lists and draft shipping/origin documents. Quantities, prices, product variants, cartons, weights and identifiers are scattered across different tables and scanned documents. Manual reconciliation can be repetitive; missing details can be dangerous if the review software silently reports green.

The proposed users are exporters' trade-document preparation and compliance teams. The proposed workflow is a locally accessible tool to flag discrepancies and present traceable explanations **before** staff finalise shipments. It does not replace legal, customs or commercial judgement.

## Demonstration, not just an academic algorithm

1. Select a synthetic invoice and packing list, or upload two PDFs in the local browser.
2. Choose local vision OCR for scanned pages. This sends page images to Qwen3-VL via Ollama running on the same computer. **Maximum two distinct scanned pages per review.**
3. Optionally enable Gemini separately for an upload test. **Gemini is OFF by default, is never automatic, and resets to OFF after each run.** No customer material is sent unless explicitly enabled.
4. Extract document-level identifiers and item tables. Compare product SKU/size/colour, quantities, unit prices, amounts, cartons and weights using deterministic rules and arithmetic checks.
5. Cross-check Qwen3-VL results with independent Windows OCR. If sources disagree, OCR fails, a required field is missing, or a page exceeds the limit, the result stays amber or red rather than silently green.
6. Show concrete issue codes, recommended checks, structured values and server-side processing time. End-to-end human review time is a **separate measurement and has not been recorded for this synthetic test set**.

## Verifiable prototype evidence (2026-12-05)

- **101 Python automated tests passed** on the user's Windows laptop, including local API upload contract, two-page limits, missing-field routing, line-item arithmetic, and the new OCR corroboration rules.
- A separate **five-case synthetic textile holdout** was generated as ten PDFs plus five ground-truth JSON files. The data and layouts were authored for this evaluation, not sampled from real Shenzhou records.
- Native-text baseline: **325/325 expected values exact**, **5/5 cases correctly triaged**, **0 false-green cases**, with per-case script processing time roughly **0.048–0.076 seconds**. These numbers do not measure scanned-image extraction, human review, or live operational accuracy.
- Image-only fixture pages have no embedded text layer; the tests confirm that OCR OFF requires review.
- Independent Windows OCR could read images but confused some separators and identifiers. Conservative disagreement flags remain enabled.
- **Live local Qwen3-VL 2B Instruct image extraction completed on Windows CPU (Gemini OFF):** five cases, **318/325** exact field/row values (**97.8%**), **4/5** exact triage decisions, **0 false-green cases**, per-case backend elapsed time **51?106 seconds**. Clean H01 was intentionally AMBER rather than incorrectly cleared because independent Windows OCR disagreed. See `results/scanned_holdout_live.json`.
- **Separate parser-only replay of the recorded live transcripts (no extra model calls):** **324/325** exact values (**99.7%**), **4/5** exact triage, **0 false greens**. Only an ambiguous missing-price line amount remained unknown. This is *postprocessing of the same model output*, not a fresh image extraction run; see `results/scanned_holdout_postprocessed.json`.
- **Targeted review evidence:** independent Windows OCR textual support for **60/65** examined values in H01, with five unconfirmed identifiers/packing cells highlighted and H01 still AMBER. This is guidance on where to start review, **not automatic corroboration**; see `results/scanned_h01_independent_evidence.json`.
- GitHub development branch: `feat/finals-reliability-ocr-multiline`. The archived live report is distinct from the replay and native baseline.

## Explain expert feedback directly

**Expert 1 — independent scanned and multi-line test cases; missing fields flagged even if initially green.**
The holdout includes a clean case, a product quantity discrepancy, a missing invoice number, a missing net-weight cell, and a mixed scanned/native PDF with a missing unit price. Native baseline cases route to green/red/red/amber/amber. The real local-vision run routes amber/red/red/amber/red with the clean case conservatively held for review; tests also force an initially-green result into amber when OCR corroboration fails. All four incomplete/discrepant cases remain non-green. Field-level evidence narrows priority checks without overriding document-level human-review gates.

**Expert 2 — prototype with hypothetical data; unclear practical basis; article-like submission.**
Describe the work as a **product prototype with a demonstration, user journey, risks, results and implementation roadmap**, not as a completed industrial deployment. Explain that Shenzhou International is the *case-study frame*, not a source of verified internal documents. No ROI, accuracy improvement, time saved, or actual firm adoption should be claimed without real-world measurements.

## Evidence needed before commercial/competition claims

1. Obtain permission to use anonymised, representative export documents from a real organisation.
2. Independently label every critical field and product row, including scans, damaged cells, mixed pages, missing fields and line variants.
3. Run blind comparisons and report denominators, per-field accuracy, row recall, false-green frequency and coverage/failure rates. Do not hide cases the model failed to process.
4. Measure operator time for the entire process, distinguishing staff review time from backend extraction.
5. Assess data protection, staff override workflow, operational constraints and failure escalation.

The initial five-case holdout is a transparent **test harness**, not a statistically representative validation study. The safe project objective is to reduce *unnecessary* human checks while guaranteeing that uncertain extraction still gets a human decision.
