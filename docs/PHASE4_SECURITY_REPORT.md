# PatramGuard AI — Phase 4 Security Report

**Date:** 2026-12-22 IST  
**Branch:** `phase3/hardening-eval-datasets`

- **Bandit (`-ll`):** 0 High/Medium issues.
- **Secret Scan (`scripts/secret_scan.py`):** 0 potential secrets detected.
- **Adversarial Suite:** Malicious JS PDF quarantine, hidden white-on-white injection, path traversal, malformed uploads, unauthorized `/report` download, HTTP 401/429/503/schema & missing-image adapter errors all verified by `pytest`.
- **Tracked Upstream CVE (`pip-audit`):** `pillow 13.0.0` (`CVE-2026-137940`, no fix version yet; mitigated via magic-byte validation, 25 MB upload limit, and safe extension allowlist).
- **Unavailable Local Tools:** `clamscan`, `semgrep`, `gitleaks`, `trivy`, `docker`, `tesseract`, `OWASP ZAP`, `PyRIT`, `Garak`, `Promptfoo`.
