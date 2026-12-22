# PatramGuard AI — Advanced Security Audit (Phase 2)

**Audit Date:** 2026-12-22 IST  
**Scope:** `D:\Project A\PatramGuard-AI` (`backend/`, `evaluation/`, `scripts/`, `frontend/`, `requirements.txt`)

## Tool Execution Truth Table

| Tool | Status | Result |
|---|---|---|
| `yara-python` | **EXECUTED** | 5 custom rules active (`security_rules/patramguard_rules.yar`), tested against `malicious_js_test.pdf` |
| `bandit` | **EXECUTED** | `0` High severity findings; `2` Medium (`B615` mitigated via `PATRAM_MODEL_REVISION`) |
| `pip-audit` | **EXECUTED** | **1 finding:** `pillow 13.0.0` (`CVE-2026-137940`, no fix version reported in index) |
| Custom Secret Scanner (`scripts/secret_scan.py`) | **EXECUTED** | `0` potential secrets detected |
| `clamscan` (ClamAV) | **UNAVAILABLE** | Honest `status="unavailable"` returned (never fakes clean) |
| `semgrep` | **UNAVAILABLE** | Not installed on host |
| `gitleaks` | **UNAVAILABLE** | Not installed on host |
| `trivy` | **UNAVAILABLE** | Not installed on host |
| `docker` | **UNAVAILABLE** | Not installed on host |
| `OWASP ZAP` / `PyRIT` / `Garak` / `Promptfoo` | **UNAVAILABLE** | Not installed on host; custom prompt-injection tests verified |

## Findings Register

| ID | Severity | Description | Impact | Fix Applied | Retest Result |
|---|---|---|---|---|---|
| **SEC-01** | **HIGH** | Explicit `PATRAM_MODE=transformers` silently fell back to mock inference. | Misleading execution mode could mask failed production deployment. | Updated `model_loader.py` & `patram_client.py` to raise `ModelAdapterError` (HTTP 503) with `silent_fallback: false`. | **FIXED** (`test_no_silent_fallback_*` pass) |
| **SEC-02** | **MEDIUM** | `pillow 13.0.0` flagged by `pip-audit` (`CVE-2026-137940`). | Potential image-parser vulnerability on untrusted crafted images. | No upstream fix version available yet. Mitigated with strict magic-byte validation, 25 MB upload limit, safe extensions, and zero external upload. Monitor PyPI for patched Pillow release. | **MITIGATED / TRACKED** |
| **SEC-03** | **MEDIUM** | Missing HTTP security headers on API responses. | Clickjacking, MIME sniffing, referrer leakage, or caching of PII responses. | Added FastAPI middleware (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Permissions-Policy`, `Cache-Control: no-store` on `/api/*`). | **FIXED** (`test_security_headers_and_downloadable_json_report` pass) |
| **SEC-04** | **MEDIUM** | SQLite did not enforce `PRAGMA foreign_keys=ON` or WAL mode. | Orphaned child records or lock contention under concurrency. | Added SQLAlchemy `connect` event setting `foreign_keys=ON`, `journal_mode=WAL`, `busy_timeout=5000`. | **FIXED** (`test_sqlite_foreign_keys_and_wal_enabled` pass) |
| **SEC-05** | **MEDIUM** | Page & crop preview endpoints lacked `verify_api_key` dependency. | Unauthorized preview access if `API_KEY` is configured. | Added `Depends(verify_api_key)` to `/pages/{n}` and `/crops/{name}` and new `/report` download route. | **FIXED** |
| **SEC-06** | **MEDIUM** | Hugging Face `from_pretrained` lacked `revision=` parameter (`Bandit B615`). | Unpinned remote code/weights supply-chain risk. | Added `PATRAM_MODEL_REVISION` config passed to both `AutoProcessor` and `AutoModelForCausalLM`. Recommend exact commit SHA in production. | **FIXED (pin SHA in prod)** |
| **SEC-07** | **MEDIUM** | `scripts/download_datasets.py` `urlopen` without URL scheme/host allowlist (`Bandit B310`). | Potential non-HTTPS URL misuse. | Added explicit `startswith("https://huggingface.co/")` check before `urlopen`. | **FIXED** |
| **SEC-08** | **LOW** | Logs did not globally attach PII/secret redaction filter. | Risk of leaking tokens or PII in stack/audit logs. | Added `SanitizingLogFilter` in `backend/utils/logging_utils.py`, wired on FastAPI lifespan startup. | **FIXED** (`test_sanitizing_log_filter` pass) |
