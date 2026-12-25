# PatramGuard AI

Project review | 25 December 2026 | Local MVP

## What works today

**Ready for a local demonstration of document review.** The application processes uploads, flags questionable fields, displays evidence and records corrections. Automatic extraction still needs validation with real optical character recognition (OCR) and BharatGen Patram 1.5-7B. Keep a reviewer in the loop.

### From upload to decision

1. **Upload.** The React and TypeScript dashboard sends a PDF, JPEG or PNG to FastAPI. Users can choose tasks including invoice, receipt and form extraction or ask a document question.
2. **Screen and prepare.** The backend checks the file, renders pages, reads available PDF text and evaluates image quality. It checks visible and hidden text for instructions. A quarantine decision stops the workflow before model inference.
3. **Extract.** The model client supports local Transformers and a vLLM endpoint. On this machine, automatic selection used `heuristic_test_only`, a rule-based reader for testing.
4. **Verify.** The application checks source text, field formats, conflicting values and calculations. It compares an independent reading and tries OCR on a field crop or page image.
5. **Decide and record.** The policy accepts supported low-risk values, sends uncertain ones for review and abstains on missing, unreadable or high-risk fields. SQLAlchemy stores records in SQLite by default. Reviewers can accept, correct or reject a value.

### Local verification

| Check | Observed result |
| --- | --- |
| Python 3.11.9 | Compilation passed. All 80 tests passed in auto mode with two dependency warnings. |
| Frontend | TypeScript and Vite builds passed. The main JavaScript bundle was 592.56 kB minified, above Vite's 500 kB warning threshold. |
| API | Three sample uploads completed. The test suite also covers evidence retrieval, correction, persistence and quarantine. |
| OCR and Patram | No OCR engine ran. The current interpreter lacks PyTorch and Transformers. No genuine model output was verified. |

### Repository snapshot

`git pull --ff-only` reported the current branch up to date. Branch `phase5/ocr-verification-and-ci` and its upstream both pointed to `f395473`. The review included 14 modified files and six untracked reports present before the review. No branch switch, commit or push was made.

## What the samples revealed

**Both invoices required review for every field.** The API reported `OCR_UNAVAILABLE_SAFE_POLICY` for all 20 invoice fields. It could read the PDFs' embedded text, but independent OCR could not confirm the values. Some fields also failed other checks.

### Fresh API results

| Demo document | Accepted | Review | Abstained |
| --- | ---: | ---: | ---: |
| Clean invoice | 0 | 12 | 0 |
| Conflicting invoice | 0 | 8 | 0 |
| Blurred receipt | 0 | 0 | 3 |

The two PDF uploads used `invoice_extraction`. The PNG used `receipt_extraction`. Results came from FastAPI's in-process test client with a temporary database and storage directory. The browser interface was built but was not exercised interactively.

### Two errors in the clean invoice

| Field | Printed value | Fallback output |
| --- | --- | --- |
| Invoice number | INV-2026-0412 | OICE |
| Total amount | 11800.00 | 10000.00 |

The invoice pattern matched the start of the heading “INVOICE” and captured the remaining letters. The total pattern matched “total” inside “Subtotal” before reaching “Total Amount”. The application flagged conflicting identifiers and the failed calculation of 10000.00 plus 1800.00 in tax. Neither incorrect value was accepted.

**Recommended fix.** Match complete field labels and prefer specific labels over shorter alternatives. Add assertions for both printed values in the clean-invoice test. Keep separate assertions for the review decision when OCR is missing. Installing OCR alone will leave the matching errors in place.

### Why the passing tests missed this

`tests/test_api_e2e.py` checks the status, number of fields and review routing for this invoice. It does not assert the two values above. The relevant patterns are in `backend/model/mock_model.py` at lines 28 and 42, with first-match selection at line 126.

A separate run forcing `mock_test_only` passed 79 of 80 tests. One test in `tests/test_phase2.py` expects the literal mode `heuristic_test_only`. The standard auto-mode run passed all 80. Keep mode-specific tests explicit when running the suite on different hardware.

## What the benchmark proves

**24 of 80 simulated fields were accepted, and all 24 matched the benchmark labels.** The remaining 56 required review, abstention or quarantine. The 100% figure applies only to the accepted subset. Overall exact match was 40%.

### StressBench rerun

| Experiment | Accepted | Wrong accepts | Review | Abstained | Quarantined |
| --- | ---: | ---: | ---: | ---: | ---: |
| E1 Direct extraction | 76 | 48 | 0 | 4 | 0 |
| E2 Validation | 56 | 28 | 20 | 4 | 0 |
| E3 Independent checks | 28 | 0 | 48 | 4 | 0 |
| E4 Crop comparison | 28 | 0 | 48 | 4 | 0 |
| E5 Full policy | 24 | 0 | 45 | 8 | 3 |

Wrong accepts are included in the accepted column. Independent checks removed the remaining wrong accepts in this sample. Crop comparison left the counts unchanged. The full policy accepted four fewer fields and quarantined three cases.

`evaluation/benchmark_runner.py` reads supplied predictions and text from the StressBench manifest. It evaluates decision rules without running the model or reading document images. It calibrated cutoffs of 0.05 and 0.55 on 40 development cases. Application defaults are 0.28 and 0.62. These differences limit how well the benchmark predicts live results.

### Validation priorities

1. **Correct the demo and run real OCR.** Fix the invoice patterns, then rerun the ten OCR cases with Tesseract. All ten reported `OCR_UNAVAILABLE` locally, so character, word and field accuracy remain unmeasured.
2. **Verify the model and application together.** Run a pinned Patram revision on suitable hardware. Then verify the application adapter, authenticated upload, extraction, stored evidence, ownership and reviewer correction on the same labeled documents.
3. **Measure real performance.** Report accuracy, acceptance coverage, review workload, errors and latency on representative held-out documents using the intended runtime settings.
4. **Reconcile documentation and CI.** The README's 46-test count, missing-workflow note and clean-invoice acceptance example are stale. The local CI edit adds phase5 branch pushes. Hosted CI was not verified.

### Colab evidence

The local source ZIP matched its SHA-256 sidecar. All 127 listed files matched the embedded manifest and working copies. The manifest records uncommitted changes. The 15-cell notebook passed schema validation. Colab execution, GPU inference and the complete authenticated model workflow remain unverified.
