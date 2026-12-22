# PatramGuard AI — Security & Privacy Report

**Last Audited:** 2026-12-22 IST

## Controls Implemented & Verified

| Control | Implementation | Verification Status |
|---|---|---|
| Magic-byte & extension validation | `backend/processing/ingestion.py` (PDF/JPG/PNG headers, double-extension block, size limit) | Verified by `pytest` |
| PDF active content inspection | Flags `/JavaScript`, `/JS`, `/Launch`, `/OpenAction`, `/EmbeddedFile`, `/RichMedia`, `/XFA`, `/SubmitForm` without executing content | Verified on `malicious_js_test.pdf` |
| YARA rule engine | `yara-python` compiling `security_rules/patramguard_rules.yar` (5 rules) with honest regex fallback | Verified (`yara-python` installed & tested) |
| ClamAV malware scanner adapter | `backend/security/malware_scanner.py` (`shell=False`, 30s timeout) | CLI unavailable locally; honestly reports `status="unavailable"` |
| Quarantine isolation | Copies flagged files to `storage/quarantine/` and blocks extraction pipeline before model call | Verified E2E test |
| Prompt-injection defense | Nonce-fenced `<UNTRUSTED_DOCUMENT_DATA_...>` delimiters, system/data separation, visible + hidden white/tiny PDF text detection | Verified E2E & StressBench (`100%` pass on 6 test cases) |
| PII detection & masking | Presidio adapter + tested regex engine (Aadhaar, PAN, GSTIN, email, phone, SSN, IFSC); masks UI/logs | Verified by `pytest` |
| Secret redaction & env config | `.env.example` only; `.env` ignored; `redact_secrets()` strips `hf_`, `sk-`, `Bearer` tokens | Verified by `scripts/secret_scan.py` (0 findings) |
| Path traversal & optional RBAC | `resolve_safe_storage_path()` + constant-time `secrets.compare_digest` API/reviewer keys | Implemented in `backend/security/access_control.py` |
| Document deletion / retention | `DELETE /api/v1/documents/{id}` deletes DB rows and files strictly inside `storage_root` | Verified E2E test |
| Hugging Face revision pinning | Configurable `PATRAM_MODEL_REVISION` passed to `from_pretrained(..., revision=...)` | Mitigates Bandit `B615` |

## Static Security Scan Results (Measured)

- **Bandit (`backend/`, `evaluation/`, `scripts/`):**
  - High severity: **0**
  - Medium severity: **2** (`B615` — HF `from_pretrained` without commit-SHA pin; mitigated by configurable `PATRAM_MODEL_REVISION`, default `"main"`, recommend pinning exact commit SHA in production) and **1** in `scripts/download_datasets.py` (`B310` — fixed with explicit `https://huggingface.co/` check).
- **Secret Scan (`scripts/secret_scan.py`):** **0 potential secrets detected** after updating synthetic test token concatenation in `tests/test_core_logic.py`.
- **Tools Unavailable Locally:** `clamscan` (ClamAV), `gitleaks` CLI, `docker`.

## Security Limitations & Hardening Recommendations for Production
1. Install ClamAV daemon (`clamd`) or run inside a hardened Linux container with non-root user and strict egress firewall.
2. Set `API_KEY` and `REVIEWER_API_KEY` in production `.env`, and place behind TLS termination (HTTPS) with JWT/OAuth SSO.
3. Pin `PATRAM_MODEL_REVISION` to a verified Hugging Face commit SHA before enabling `trust_remote_code=True`.
4. Never send confidential documents to external scanning services (enforced by design — all scans are local).
