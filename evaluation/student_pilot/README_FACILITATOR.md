# TradeCheck student pilot ? facilitator only

## Purpose
Evaluate whether TradeCheck helps reviewers identify predefined discrepancies in fictional textile export document pairs, how often it produces false alarms or misses issues, and total review time. This is a usability/feasibility pilot, not a validation of Shenzhou International operations.

## Before inviting students
- Obtain the required supervisor/university approval and participant consent. Participation must be voluntary; do not collect names, student IDs, phone numbers, or sensitive information. Use participant codes only.
- Use only the synthetic PDFs in this folder. Do not use actual company/customer documents without written permission and an approved privacy process.
- Tell participants that TradeCheck is an experimental advisory prototype, not a customs or legal approval tool.
- Keep this facilitator file and `ANSWER_KEY_FACILITATOR_ONLY.csv` away from participants until all reviews are complete.
- Use the same laptop, screen size, browser, network state and model settings for all TradeCheck sessions. Record any failures.

## Design (counterbalanced, independent review)
Each participant reviews four document pairs: two manually and two with TradeCheck. They must not review the same case twice. Allocate participants in blocks of four using the schedule below, then repeat the block. Across the block, every case appears in both methods and first/second positions are balanced.

| Participant slot | First method | Manual cases | TradeCheck cases |
|---|---|---|---|
| A | Manual | P01, P04 | P02, P03 |
| B | TradeCheck | P02, P03 | P01, P04 |
| C | Manual | P05, P08 | P06, P07 |
| D | TradeCheck | P06, P07 | P05, P08 |

This is a starter schedule; rotate case assignments for the next block so the same four cases do not always appear in one method. Use a new participant code for every person. Do not reveal the answer key or known injected errors.

## Session steps
1. Explain consent, privacy, the advisory nature of results and withdrawal option. Obtain consent before timing.
2. Give each participant their four case IDs and the appropriate PDFs.
3. Manual task: ask them to compare the invoice and packing list, list suspected discrepancies/missing fields, and record confidence. Start stopwatch when PDFs are opened; stop when their answer is submitted. No AI assistance or internet search.
4. TradeCheck task: participant opens the local app, selects Upload your PDFs, uploads the assigned invoice and packing PDFs, leaves Gemini OFF, leaves local Qwen3-VL OFF for text-native pairs, and turns on local Qwen3-VL only for scanned/mixed cases when specified. Leave optional text LLM OFF for the primary deterministic comparison. Record the app's result, issue codes/labels, any warnings, and operator time from upload start through reading and saving the report.
5. Do not let participants see the same case in both conditions. Do not coach them on the known fault.
6. After all reviews, compare participant findings with the facilitator answer key. Score issue-level TP/FP/FN, false-green cases, and exact total time.
7. Record technical failures and participant comments separately. Do not delete failed runs; label them and explain exclusions.

## Important limitations
- The existing sample PDFs are synthetic. The UNECE package is a separately published fictional example and its transformed text is not raw-PDF extraction.
- The five scanned holdout pairs are synthetic. They test OCR and missing-field handling but are not a representative external benchmark.
- A clean case can be AMBER due to OCR disagreement; do not override the status to improve results.
- The prototype supports a limited set of recognizable layouts. Unfamiliar layouts, merged cells and wrapped rows may need review.
- Report sample size, participant experience, case mix, order, failures and uncertainty. Do not claim 100% accuracy or real-world Shenzhou error rates.

## Scoring
Use the CSV template. Ground-truth issue IDs are in the facilitator-only key. Treat a warning as a detection only if it identifies the correct underlying issue; generic amber alone is not a true positive for a specific mismatch. Record false alarms as FP and missed issues as FN. For clean cases, an unnecessary issue is FP. Separately count a GREEN result on a case with a known required field missing as a false green.
