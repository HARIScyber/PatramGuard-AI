# Phase 0 Repository Discovery

**Discovery date:** 2026-12-24  
**Branch:** `phase5/ocr-verification-and-ci`  
**Starting SHA:** `b48bc985fdcd13d6752f7286f55dfaf8e2219999`  
**Working tree:** clean at discovery time

## Architecture

PatramGuard AI is a FastAPI and SQLite application with a React/Vite frontend. The backend pipeline is coordinated by `PatramGuardOrchestrator` and runs file security, document understanding, prompt-injection scanning, Patram extraction, independent verification/OCR, risk scoring, and decision policy stages. SQLAlchemy persists documents, pages, extracted fields, security events, audit logs, review items, and evaluation runs.

The model boundary is implemented in `backend/model/patram_client.py`. It supports the target `bharatgenai/Patram1.5-7B` through local Transformers or an OpenAI-compatible vLLM endpoint, plus explicitly labelled test-only mock/heuristic modes. The current local environment cannot demonstrate real model inference.

## Implemented features

- Magic-byte, extension, SHA-256, PDF active-content, YARA/ClamAV, and prompt-injection checks.
- File and post-understanding security gates with quarantine before downstream extraction.
- Typed extraction, evidence, verification, risk, decision, and execution-mode schemas.
- SQLite persistence and audit records for pipeline results.
- Independent-reader/OCR detection, field validation, crop verification, and reviewer correction workflow.
- Evaluation adapters, stress-bench fixtures, backend tests, and a frontend buildable with Vite.

## Confirmed gaps for this execution

- Upload handling calls `UploadFile.read()` without a bounded receive loop.
- API-key checks are optional in every environment; production startup does not fail closed when secrets are missing.
- Review listing, prompt testing, evaluation, and dashboard routes are not consistently protected.
- PDF page/image pixel limits, processing concurrency, and queue limits are not represented in configuration or enforced at ingestion.
- No GitHub Actions workflow is present in the checkout.
- Real Patram inference and real OCR execution remain environment-dependent and unverified locally.
- Dependency audit status, including the reported Pillow advisory, needs a current tool/database check.

## Existing tests and external blockers

The repository contains unit, API, processing, security, model-adapter, verification, evaluation, and phase regression tests. Existing documentation reports 46 passing tests and a successful frontend build, but those results must be re-run after implementation. GPU/model weights, gated Hugging Face access, and a trusted inference endpoint are not available in the current environment, so real inference cannot be claimed without those dependencies.

## Files targeted first

- `backend/config.py` — security policy and resource-limit settings.
- `backend/security/access_control.py` — fail-closed production authorization and role checks.
- `backend/processing/ingestion.py` — bounded upload and content/resource validation helpers.
- `backend/api/document_routes.py` — bounded upload integration and admin protection.
- `backend/api/review_routes.py`, `backend/api/evaluation_routes.py` — route authorization.
- `backend/main.py` — production startup validation.
- `tests/test_security_hardening.py` — regression coverage for the new security boundaries.

