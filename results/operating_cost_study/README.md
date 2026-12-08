# TradeCheck operating-cost study (8 December 2026)

## Scope

Synthetic invoice/packing-list pairs only; no real customer/shipment data. Base prototype revision 71d2e15. Windows 11, Ryzen 7 8745HS (8C/16T), 19.8 GiB usable RAM, Qwen3-VL 2B Instruct via Ollama CPU runner. One pair is the unit of work. Backend elapsed time excludes browser interaction and human follow-up. Laptop connected to AC; no wall power meter.

## Direct backend timing

| Document/mode | n | Mean elapsed (s) | Range (s) | Outcome |
|---|---:|---:|---:|---|
| Native standard PDF | 5 | 0.0177 | 0.0146–0.0231 | GREEN |
| Native multiline textile PDF | 5 | 0.0202 | 0.0162–0.0325 | GREEN |
| Native quantity mismatch | 5 | 0.0175 | 0.0146–0.0202 | RED |
| H01 both scanned, Qwen | 2 | 87.480 | 48.83–126.13 | AMBER |
| H02 quantity discrepancy, Qwen | 2 | 38.352 | 19.01–57.69 | RED |
| H05 mixed PDF missing price, Qwen | 2 | 39.533 | 14.32–64.74 | AMBER |
| H05 Gemini attempt | 1 | 3.940 | single failed request | RED/fallback |

22 detailed attempts: 15 native, 6 Qwen, 1 failed Gemini. Plus 11 previous HTTP trials (9 native samples and 2 Qwen) for 33 total records. The earlier native multiline sample path used internal text; the new benchmark uses real generated PDFs. Repeated fixtures are not independent samples; cache state and other host activity were not controlled. Later Qwen reruns had markedly lower prompt evaluation duration (consistent with warm/reused computation), not a production speed guarantee.

## Corrected process attribution (reruns)

| Qwen case | Elapsed s | Python & children peak RSS MiB | Ollama & children peak RSS MiB | Ollama CPU-s | Host mean CPU % | Vision pages |
|---|---:|---:|---:|---:|---:|---:|
| H01 | 48.829 | 342.97 | 3483.95 | 310.078 | 91.67 | 2 |
| H02 | 19.009 | 277.05 | 3482.89 | 133.125 | 86.52 | 1 |
| H05 | 14.322 | 282.80 | 3489.41 | 95.938 | 85.92 | 1 |

Corrected local reruns extracted 194/195 reference values exactly; the H01 clean pair remained AMBER (conservative false alert), H02 RED, and H05 AMBER. All local runs used zero Gemini calls. CPU time sums across logical processors; RSS is sampled resident memory and may double-count shared pages. Short-lived children and peaks between 0.5-second samples may be missed.

**Important monitor limitation:** the first detailed file (081422Z) and Gemini file (081838Z) captured processes named Ollama only and missed its separate llama-server child. Do not use their Ollama/combined RSS or CPU-seconds for model attribution. The corrected file (081905Z, monitor_revision ollama_descendants_v2) tracks descendants. Earlier times, OCR calls and system/Python observations remain valid. Native runs are too short for accurate sampled CPU percentages; Python CPU time includes monitor overhead.

## Gemini

One explicit synthetic H05 page request returned HTTP 503 after 3.908 seconds, no token usage metadata, zero pages processed. Stop-on-error protection routed incomplete documents non-GREEN (RED). No retry was performed. No confirmed billed amount; do not treat this as successful OCR, or as proof of a zero charge. Gemini remains OFF by default.

Official Google Standard Gemini 3.8 Flash rates as checked 8 Dec 2026: USD 0.75/million input, 3.75/million output (including thinking), 0.075/million cached input through 31 Dec; 1.50/7.50/0.15 from 1 Jan 2027. Eligible free-tier use is zero within limits. Billing tier not verified. Source: https://ai.google.dev/gemini-api/docs/pricing

## Cost model

- Electricity per pair = P_avg(W) * t_seconds / 3,600,000 * electricity tariff(CNY/kWh); use measured power or disclose scenario assumptions.
- API USD = ((prompt-cached)*input_rate + cached*cached_rate + (candidate+thought)*output_rate)/1,000,000; convert using dated FX. Native/Qwen per-request cloud fees = 0.
- Fully allocated TradeCheck cost C_TC = electricity + API + (hardware acquisition - residual)/lifetime pairs + period maintenance/period pairs + hourly wage*residual human seconds/3600.
- Manual cost = hourly wage*manual seconds/3600. Saving = manual cost minus C_TC; saving percentage = saving/manual cost*100 (if denominator positive).
- Illustrative base case only: 50 W and 0.80 CNY/kWh, applied to observed mean times: native standard 0.0000002 CNY, H01 Qwen 0.0009720 CNY, H02 Qwen 0.0004261 CNY, H05 Qwen 0.0004393 CNY, for active electricity only. Actual electricity, tariff, wages, hardware depreciation, maintenance and actual API bills are not measured.

No claim of company-wide cost savings is supported. Include the human follow-up cost for AMBER/RED and measure real independent document cases before generalizing.

## Reproduction

Prerequisites: existing project dependencies, psutil; local Qwen model installed and Ollama running.

```powershell
py evaluation/operating_cost_benchmark.py --quick
py evaluation/operating_cost_benchmark.py --qwen-only --quick
# Optional: intentionally consume quota for one synthetic scanned page only
py evaluation/operating_cost_benchmark.py --gemini-one
```

The script does not log credentials, only aggregate timings, synthetic field scores, resource samples and provider metadata. Never enable Gemini for real documents without appropriate authorization. Raw timestamped JSON files preserve the observed tests (including the initial monitor limitation).
