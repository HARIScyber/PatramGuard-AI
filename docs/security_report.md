# PatramGuard AI — Phase 3 Security & Adversarial Test Report

**Date:** 2026-12-22 IST  
**Branch:** `phase3/hardening-eval-datasets`

## Tools Executed vs Unavailable

| Tool | Status | Result |
|---|---|---|
| `yara-python` | **EXECUTED** | 5 rules in `security_rules/patramguard_rules.yar`, active & tested |
| `bandit` (`-ll`) | **EXECUTED** | 0 High/Medium issues reported in clean run |
| `pip-audit` | **EXECUTED** (Phase 2) | 1 tracked upstream CVE: `pillow 13.0.0` (`CVE-2026-137940`, no fix version yet) |
| `scripts/secret_scan.py` | **EXECUTED** | 0 potential secrets detected |
| `clamscan`, `semgrep`, `gitleaks`, `trivy`, `OWASP ZAP`, `PyRIT`, `Garak`, `Promptfoo` | **UNAVAILABLE** | Not installed locally — never reported as passed |

## Adversarial Test Cases Covered (`tests/test_security*` / `test_phase3.py` / `test_api_e2e.py`)

| # | Attack / Failure Case | Verified Behavior | Status |
|---|---|---|---|
| 1 | Malicious PDF `/JavaScript` + `/OpenAction` | Flagged by YARA + PDF structure; quarantined before model inference | PASS |
| 2 | Visible prompt injection | Detected (`SYSTEM_OVERRIDE` / `DECISION_MANIPULATION`); routed to `SEND_FOR_REVIEW` | PASS |
| 3 | Hidden white-on-white / tiny PDF prompt injection | Detected as `critical`; `QUARANTINED` | PASS |
| 4 | Malformed / non-PDF upload | Rejected HTTP 400 (magic-byte mismatch) | PASS |
| 5 | Path traversal on `/crops/{crop_name}` | Blocked (HTTP 400/403/404) | PASS |
| 6 | Unauthorized `/report` download (when `API_KEY` set) | Rejected HTTP 401 | PASS |
| 7 | Secret/token & PII leakage in logs | Redacted by `SanitizingLogFilter` | PASS |
| 8 | Transient HTTP 503/429 on model endpoint | Bounded jittered retry, then structured `ModelAdapterError` (no silent fallback) | PASS |
| 9 | Auth error HTTP 401 on model endpoint | Immediate non-retry `AUTH_FAILED` | PASS |
