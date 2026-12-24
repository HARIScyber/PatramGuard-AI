# Implementation Baseline

**Verified:** 2026-12-24  
**Branch:** `phase5/ocr-verification-and-ci`  
**HEAD:** `b48bc985fdcd13d6752f7286f55dfaf8e2219999`

## Working tree at baseline

The repository already contained uncommitted implementation work from the previous hardening pass. Those changes were preserved and not reset or overwritten.

Modified files at baseline:

- `.env.example`, `.gitignore`, `DEVELOPMENT_LOG.md`
- `backend/agents/orchestrator.py`, `backend/agents/understanding_agent.py`
- `backend/api/document_routes.py`, `backend/api/evaluation_routes.py`, `backend/api/review_routes.py`
- `backend/config.py`, `backend/main.py`, `backend/processing/ingestion.py`
- `backend/security/access_control.py`

Untracked files at baseline:

- `.github/workflows/ci.yml`
- `docs/DEPENDENCY_SECURITY_REPORT.md`
- `docs/MASTER_EXECUTION_REPORT.md`
- `docs/PHASE0_REPOSITORY_DISCOVERY.md`
- `tests/test_security_hardening.py`

## Existing architecture

The project is a FastAPI + SQLAlchemy/SQLite backend with a React/Vite frontend. `PatramGuardOrchestrator` coordinates security, document understanding, extraction, verification, risk and decision stages. The model adapter supports real Patram Transformers/vLLM modes and explicitly labelled mock/heuristic modes.

## Baseline validation

Command:

```text
python -m pytest -q
```

Result: **53 passed, 1 existing FastAPI/httpx deprecation warning**.

## Relevant known gaps before this milestone

- `VerificationAgent` detected OCR availability but did not call `read_image_with_ocr()`.
- Native PyMuPDF/regex extraction could be labelled as an independent reader even when no OCR executed.
- Authentication used global API keys and did not bind documents to users.
- Processing rate limits, queue limits and timeouts were configuration-only.
- Real Patram inference, remote CI and dependency scans were not verified.

## Scope for this milestone

Integrate observable OCR execution into field verification, preserve OCR/native-reader metadata separately, add safe unavailable/failure handling, and add regression tests without discarding the existing deterministic verification path.

