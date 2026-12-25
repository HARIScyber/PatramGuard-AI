# Execution plan | 25 December 2026

Base `phase5/ocr-verification-and-ci` at `f395473`, 14 tracked modifications, eight untracked files and nothing staged. Baseline 80 passed with two warnings using temporary storage and SQLite. Preserve existing edits and the current Colab bundle. Track local changes separately from hosted evidence.

1. Reproduce first-match label errors in the heuristic and verification readers. Bind matches to their page, validate arithmetic and conflicts, and assert printed values.
2. Exercise the existing CPU OCR worker with an installed engine. Add structured page evidence and measure labeled synthetic cases including scans, rotation and failure cases.
3. Check official model metadata, runtime dependencies and capacity before attempting inference. Never substitute fixtures for model output.
4. Separate OCR provenance from native text, require independent evidence, expose decision reasons in the UI and keep real hybrid validation conditional on actual inference.
5. Evaluate synthetic labels by category and field, keeping each execution mode and its denominators separate.
6. Run local functional API tests with isolated storage. Trace permitted reviewer actions, persistence and audit records. Document scope limits.
7. Extend the existing edited CI workflow in place. Run local compilation, lint, tests, type checks, build and configuration checks. Verify hosted evidence separately if available.
8. Inspect deployment configuration and operational prerequisites. Record remaining gaps, exact checks, initial and final inventories in the master report.

Run pytest and inspect the working diff after each stage. Write evidence only for executed work. No cloud session, branch change, commit, push or deployment.
