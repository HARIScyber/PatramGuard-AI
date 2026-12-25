# Measured CPU benchmark | 25 December 2026

The 18 synthetic documents contain 22 requested field outcomes across 19 pages. Twenty require a value, one a missing-field abstention and one an explicit ambiguity. I checked the rendered fixtures against the printed labels. The same small set was used for debugging. These are regression results, with no held-out performance claim.

## Separate runs

- **RapidOCR plus label reader.** All 18 completed. CER 1.56%, WER 11.50%, field outcomes 21/22, average 2660.04 ms. See results/cpu_ocr_validation.json.
- **RapidOCR plus application heuristic and decision engine.** All 18 completed, average 3881.39 ms including validation through decision. Exact field outcomes 21/22, value precision 19/21 (90.48%), recall 19/20 (95%), F1 92.68%. Both conflicting candidates count against value precision even though correctly withheld. Field outcomes sent to review 20/22, abstention 2/22. **Automatic coverage 0/22. Accuracy among accepted fields is undefined.** The parser and verifier share OCR on scans. Human workload includes abstentions in the application's queue.
- **Simulation.** The previously stored StressBench run eval_4515fd24d2 measured 24 correct accepts on 80 supplied predictions. It predates this change. No genuine Patram result is included.
- **Patram-only and hybrid.** BLOCKED. No samples.

All 21 emitted values had text on the correct reference page and matched the grounding rule, so unsupported rate was 0/21. This is a text-presence check, not a human judgment of region accuracy. Wrong automatic accepts among incorrect outcomes were 0/1. Correct nonempty predictions lost to abstention were 0/19. Review is counted separately. These zero rates cannot establish autonomous safety. Memory peaks were not measured.

The initial application run returned “ber” for the certificate number because a shortened label matched before “Number”. A complete-label fix and three regression cases corrected that. The mixed-language field remains an abstention in both runs. The adversarial case contains plausible distractor numbers. It is a field-selection test. The multi-page case uses a scanned PDF. The handwriting-style case is tilted print.

## Per-category results

Each row shows one document. The final column counts correct application outcomes. The JSON includes field decisions and per-category metrics. Run python -m evaluation.cpu_validation in the CPU environment. Recreate the OCR-only JSON separately with the README command.

| Category | OCR CER | OCR WER | Policy latency, ms | Exact fields |
|---|---:|---:|---:|---:|
| clean_printed | 0.00% | 0.00% | 3157.89 | 1/1 |
| low_resolution | 4.44% | 66.67% | 2501.91 | 1/1 |
| blurred | 8.89% | 100.00% | 2504.13 | 1/1 |
| skewed | 0.00% | 0.00% | 6964.63 | 1/1 |
| noisy | 0.00% | 0.00% | 4418.59 | 1/1 |
| faint_text | 0.00% | 0.00% | 5495.34 | 1/1 |
| multi_page | 0.00% | 0.00% | 6466.15 | 1/1 |
| table | 1.75% | 15.38% | 3206.08 | 1/1 |
| handwritten_style | 0.00% | 0.00% | 3228.02 | 1/1 |
| multilingual_code_mixed | 12.96% | 25.00% | 3047.28 | 0/1 |
| rotated | 0.00% | 0.00% | 2933.62 | 1/1 |
| partial | 0.00% | 0.00% | 3523.03 | 2/2 |
| numerical | 0.00% | 0.00% | 4377.95 | 2/2 |
| receipt | 0.00% | 0.00% | 5182.48 | 1/1 |
| certificate | 0.00% | 0.00% | 3317.94 | 1/1 |
| financial | 0.00% | 0.00% | 3117.64 | 2/2 |
| ambiguous | 0.00% | 0.00% | 2912.58 | 1/1 |
| adversarial | 0.00% | 0.00% | 3509.73 | 2/2 |

## Per-field application outcomes

| Field | Outcomes | Exact | Review rate | Coverage |
|---|---:|---:|---:|---:|
| amount_paid | 1 | 100.00% | 100.00% | 0.00% |
| balance_due | 1 | 100.00% | 100.00% | 0.00% |
| certificate_number | 1 | 100.00% | 100.00% | 0.00% |
| invoice_number | 2 | 100.00% | 50.00% | 0.00% |
| subtotal | 1 | 100.00% | 100.00% | 0.00% |
| total_amount | 16 | 93.75% | 93.75% | 0.00% |
