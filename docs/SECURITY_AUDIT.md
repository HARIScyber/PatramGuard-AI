# Security Audit

**Scope:** Source/config review and available local observations; this is not a penetration test.

## Findings

- Upload validates extension, magic header, size and PDF markers, but reads the full upload into memory before applying size limit. PDF token scans are heuristic and do not replace a hardened parser/sandbox.
- YARA Python module is installed in this runtime. Rule behavior was not independently fuzzed. ClamAV CLI presence was not confirmed as installed; prior project records say unavailable.
- Prompt scanning includes visible/hidden text logic. The audit found that text-scan quarantine previously continued into extraction. This update adds an immediate halt and regression test; the 46-test suite passes.
- API and reviewer key checks are bypassed when corresponding settings are empty; `.env.example` defaults to empty. Review queue listing is unprotected even when a reviewer key is configured; prompt-test and evaluation/dashboard routes are also unprotected. Require keys outside local development and protect endpoints according to the data they expose.
- Storage path checks are used for crop retrieval; SQLAlchemy ORM query use reduces direct SQL injection exposure. No rate limiter was found in inspected app setup.
- PII masking/log sanitization are implemented, but database document and field content remains sensitive data. Configured retention has no verified scheduled purge mechanism.
- Dockerfile uses floating base tag `python:3.11-slim`, installs unpinned ranges from requirements, runs as default root, and was not built. Pin image/deps, run non-root, and add health/read-only restrictions appropriate to deployment.
- No GitHub workflows, Semgrep, Gitleaks, Trivy, ZAP, Garak, PyRIT, Promptfoo or ClamAV execution evidence was found in this audit. Bandit/secret scan claims are historical reports, not rerun here.

## Dependency vulnerability: Pillow

The official GitHub advisory for [CVE-2026-137940](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) reports a moderate availability issue in Pillow ImageMath integer division/modulo on crafted mode-I image values. The project records Pillow 13.0.0; current advisory data indicates versions before 13.1.0 are affected. The code uses Pillow for document images, although the specific vulnerable ImageMath operation was not identified in the inspected path. Treat the dependency as affected and update to a fixed version (13.1.0 or later, subject to compatibility), regenerate lock/pins, and rerun tests/audit. Do not dismiss solely because exploit preconditions are narrow.

## Local checks and limitations

YARA import succeeded. External OCR packages and model runtime packages were absent. No ClamAV command or Docker executable was confirmed. `pip-audit`, Bandit, Semgrep, Gitleaks, Trivy, ZAP and adversarial model tools were not run in this audit. The 45 unit tests passed but do not establish security assurance.

## Priorities

P0: halt on injection quarantine. P1: bound upload streaming; enforce auth by environment; add rate and concurrency limits; install fixed Pillow; configure scheduled retention and least-privilege storage. P2: CI scanners, non-root container, parser fuzzing, malicious file corpus, and deployment-specific ZAP/ClamAV validation.

