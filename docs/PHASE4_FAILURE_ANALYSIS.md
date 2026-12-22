# PatramGuard AI — Phase 4 Failure Analysis

**Run Reference:** `eval_6e0ecf8121` (`heuristic_test_only`, synthetic StressBench test split `N=80`).

- **Silent Errors (wrong & ACCEPTED):** `0` (vs `48` in E1).
- **Caught Errors (wrong & REVIEW/ABSTAIN/QUARANTINED):** `48`.
- **Primary Remaining Engineering Risk:** In local heuristic mode, both primary extraction and independent reader consume PyMuPDF text (`shared_model=True`), explicitly flagged in `VerificationOutcome.correlated_error_limitation`. Once connected to real Patram 1.5 (vision VLM) via `vllm_endpoint`, the PyMuPDF reader becomes genuinely independent across modalities.
- **Calibration Gap:** E5 ECE (`0.370`) reflects conservative risk clamping on corrupted fields; recalibrate with Platt/isotonic scaling once real Patram 1.5 outputs are collected.
