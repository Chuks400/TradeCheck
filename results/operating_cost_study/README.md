# TradeCheck Operating Cost Study

**Date:** 8 December 2026

## 1. Overview

We conducted this experiment to understand how much time and computing resources TradeCheck requires to verify commercial invoices and packing lists. We also wanted to estimate the operating cost of running the system.

All tests were carried out using synthetic documents. No real customer or shipment information was used.

### Test Environment

- Operating system: Windows 11
- Processor: AMD Ryzen 7 8745HS (8 cores, 16 threads)
- Available RAM: 19.8 GiB
- Local AI model: Qwen3-VL 2B Instruct
- AI runtime: Ollama (CPU)
- Project revision: `71d2e15`

The laptop was connected to a power supply throughout the experiment. Each test involved one invoice and packing-list pair.

## 2. Processing Time

We ran TradeCheck using different types of documents to see how long the system took to extract and verify their information.

Python automatically recorded the backend processing time for each test. This does not include the time spent uploading documents through the browser or reviewing the final results.

| Document type | Runs | Average time (s) | Time range (s) | Result |
|---|---:|---:|---:|---|
| Standard PDF | 5 | 0.0177 | 0.0146–0.0231 | GREEN |
| Multiline textile PDF | 5 | 0.0202 | 0.0162–0.0325 | GREEN |
| Quantity mismatch PDF | 5 | 0.0175 | 0.0146–0.0202 | RED |
| H01: Scanned documents (Qwen) | 2 | 87.480 | 48.83–126.13 | AMBER |
| H02: Quantity discrepancy (Qwen) | 2 | 38.352 | 19.01–57.69 | RED |
| H05: Mixed PDF with missing price (Qwen) | 2 | 39.533 | 14.32–64.74 | AMBER |
| H05: Gemini API test | 1 | 3.940 | Failed request | RED |

We recorded 22 detailed test attempts and 11 earlier HTTP tests, giving a total of 33 records.

Native PDFs were processed much faster because the system could extract their text directly. Scanned documents took longer because they required AI-based information extraction.

Some repeated Qwen tests were faster than the initial runs, possibly because the model was already loaded or reused previous computations. Since cache conditions and other laptop activities were not controlled, these results should not be treated as guaranteed processing speeds.

The earlier multiline test used internal text, while the updated benchmark used generated PDF files.

## 3. CPU and Memory Usage

We used a Python monitoring tool to record the CPU and memory usage during document processing.

The table below shows the corrected measurements from the Qwen tests.

| Measurement | H01 | H02 | H05 |
|---|---:|---:|---:|
| Processing time (s) | 48.829 | 19.009 | 14.322 |
| Python peak memory (MiB) | 342.97 | 277.05 | 282.80 |
| Ollama peak memory (MiB) | 3483.95 | 3482.89 | 3489.41 |
| Ollama CPU time (s) | 310.078 | 133.125 | 95.938 |
| Average system CPU usage | 91.67% | 86.52% | 85.92% |
| Pages processed by AI | 2 | 1 | 1 |

The local AI model used approximately 3.4 GiB of resident memory during these tests.

TradeCheck correctly extracted 194 out of 195 reference values in the corrected Qwen tests. The H01 document pair was clean but received an AMBER result. H02 received RED, while H05 received AMBER.

No Gemini API calls were made during these local tests.

### Monitoring Notes

During the initial experiment, we noticed that the monitoring tool did not include the separate `llama-server` process used by Ollama. We corrected the monitoring script and repeated the tests.

For accurate Ollama CPU and memory measurements, use:

`detailed_20261208T081905Z.json`

The following earlier files are still useful for processing times and other observations, but not for measuring Ollama's complete resource usage:

- `detailed_20261208T081422Z.json`
- `detailed_20261208T081838Z.json`

CPU time is accumulated across multiple processor cores. Memory was sampled every 0.5 seconds, so some short-lived processes or memory peaks may have been missed. Shared memory may also be counted more than once.

The native PDF tests were too fast to obtain reliable sampled CPU percentages. Python CPU time also includes monitoring overhead.

## 4. Gemini API Cost

We tested Gemini using one synthetic scanned page. However, the request returned an HTTP 503 error after approximately 3.9 seconds.

No pages were successfully processed, and no token usage information was returned. The system stopped the AI extraction process and marked the incomplete documents as RED.

Since the request failed, we could not confirm the actual API charge.

For the cost estimation, we used Google's published Gemini 3.8 Flash pricing as recorded on 8 December 2026.

| Token type | Price per million tokens (USD) |
|---|---:|
| Input | $0.75 |
| Output, including thinking tokens | $3.75 |
| Cached input | $0.075 |

The published rates from 1 January 2027 were $1.50, $7.50 and $0.15 respectively.

Eligible free-tier usage is free within the applicable limits. The billing tier used during our experiment was not verified.

Pricing source: https://ai.google.dev/gemini-api/docs/pricing

Gemini is disabled by default in TradeCheck.

## 5. Electricity Cost Estimation

We did not have a power meter to measure the actual electricity consumed by the laptop. Instead, we used the following assumptions to estimate the electricity cost:

- Average laptop power consumption: 50 W
- Electricity price: ¥0.80 per kWh

### Calculation

Electricity cost = (Power in watts × Processing time in seconds ÷ 3,600,000) × Electricity price

Using the average processing times from our experiment, we obtained the following estimates:

| Document type | Estimated electricity cost (CNY) |
|---|---:|
| Standard native PDF | ¥0.0000002 |
| H01 scanned documents | ¥0.0009720 |
| H02 quantity discrepancy | ¥0.0004261 |
| H05 mixed PDF | ¥0.0004393 |

These figures represent estimated electricity costs during active document processing, not the total cost of operating TradeCheck.

## 6. Operating Cost Calculation

To estimate the overall cost of using TradeCheck, we considered the following factors:

- Electricity consumption
- AI API charges
- Hardware depreciation
- System maintenance
- Human review when necessary

The overall cost can be calculated as:

**TradeCheck cost = Electricity cost + API cost + Hardware depreciation per document pair + Maintenance cost per document pair + Human review cost**

Hardware depreciation per pair = (Hardware purchase price − Residual value) ÷ Total lifetime document pairs

Maintenance cost per pair = Maintenance expenses during a period ÷ Number of pairs processed during that period

Human review cost = Hourly wage × Review time in seconds ÷ 3,600

For Gemini, the API cost depends on the number of input, cached input and output tokens used. The local Qwen model and native PDF extraction do not require per-request cloud API payments.

API cost (USD) = [(Uncached input tokens × Input rate) + (Cached input tokens × Cached input rate) + (Output and thinking tokens × Output rate)] ÷ 1,000,000

## 7. Manual Verification Cost

The cost of manually verifying documents depends on the employee's hourly wage and the time required to complete the verification.

Manual verification cost = Hourly wage × Manual verification time in seconds ÷ 3,600

Cost savings = Manual verification cost − TradeCheck operating cost

Savings (%) = (Cost savings ÷ Manual verification cost) × 100

Documents marked AMBER or RED may still require human review, so the time and cost of this additional work should also be included.

## 8. Experiment Files

The following files contain the results recorded during the experiments:

| File | Description |
|---|---|
| `detailed_20261208T081905Z.json` | Corrected Qwen CPU, memory and processing measurements |
| `detailed_20261208T081422Z.json` | Initial benchmark results |
| `detailed_20261208T081838Z.json` | Gemini API test results |
| `raw_measurements.csv` | Earlier benchmark results in CSV format |
| `raw_measurements.json` | Earlier benchmark results in JSON format |

## 9. Running the Experiment

To repeat the experiment, install the project dependencies and `psutil`. Make sure Ollama is running and the required Qwen model is installed.

Run the standard benchmark:

```bash
py evaluation/operating_cost_benchmark.py --quick
```

Run the local Qwen benchmark:

```bash
py evaluation/operating_cost_benchmark.py --qwen-only --quick
```

Run an optional Gemini API test using one synthetic scanned page:

```bash
py evaluation/operating_cost_benchmark.py --gemini-one
```

The benchmark script records processing times, resource usage, extraction accuracy and API response information without storing API credentials.

The Gemini test may consume API quota. Real customer documents should not be sent to external AI services without proper authorization.

## 10. Conclusion

The experiment helped us understand the processing speed and computing resources required by TradeCheck.

Native PDFs were processed quickly, while scanned documents required more time and computing resources because of AI-based extraction.

The processing times, CPU usage and memory usage were obtained from actual tests. However, electricity costs were estimated, and actual API charges, employee wages, hardware depreciation and maintenance costs were not measured.

Further testing with independent document samples and actual business operating costs would help us determine how much time and money TradeCheck could save in a real business environment.
