# PatramGuard AI Project Audit

**Audit date:** 2026-12-24  
**Branch / commit:** `phase5/ocr-verification-and-ci` / `9e7f524eea2b324b9c017d6edf465f5222932a8c`  
**Remote:** `origin` → `https://github.com/HARIScyber/PatramGuard-AI.git`  
**Scope:** Read-only source and Git inspection, local pytest and frontend build. No code fixes, commit, push, or deployment performed.

## Executive summary

This is a feature-rich local MVP with a working FastAPI/SQLite backend, React dashboard, deterministic extraction pipeline, security checks, verification and evaluation components. It is not currently demonstrated with real Patram 1.5 inference. The current benchmark is explicitly simulated. The real-model adapters are present, but this host lacks CUDA, model dependencies, credentials, and an endpoint.

Local verification: **45 pytest tests passed** (two deprecation warnings); frontend `npm.cmd run build` passed with a 592.56 kB minified JavaScript chunk warning. No `.github/workflows/` directory exists, so there is no repository CI workflow to inspect and no GitHub run status was verified. Docker and external OCR engines were not tested/available from this runtime inspection.

The audit found that after the post-understanding prompt-injection scan marked a document quarantined, the orchestrator continued to extraction. This was fixed before publishing this audit by adding an early halt and a regression test; the updated suite passes 46 tests. File upload still reads the complete body before enforcing the configured maximum. API/reviewer keys remain optional and default to disabled.

## Repository state and structure

The prompt's branch and latest commit match actual Git state. `git status --short` was empty. Recent history includes the phase 5 OCR/CI-named commit, but the repository contains no `.github` workflow directory. The project is organized into `backend/` (API, agents, model, processing, verification, risk, security, database), `frontend/`, `evaluation/`, `datasets/`, `scripts/`, `security_rules/`, `tests/`, `results/`, and `docs/`.

## Architecture and implementation status

| Feature | Implemented | Tested | Real execution verified | Remaining issues |
|---|---|---|---|---|
| FastAPI application and routes | COMPLETE | Local tests pass | Local only | Auth is optional; no deployed service checked |
| React dashboard | COMPLETE | Build passes | Local build only | Large chunk warning; browser end-to-end not run |
| SQLite persistence and additive migration | COMPLETE | Covered by project tests | Local tests only | Retention policy is configured but no scheduled cleanup was verified |
| Seven named agents/components | PARTIALLY COMPLETE | Unit/integration coverage exists | Deterministic Python pipeline | These are not autonomous LLM agents; orchestration is fixed-order |
| Real Patram Transformers adapter | PARTIALLY COMPLETE | Adapter tests only | BLOCKED | No actual model load/inference here; compatibility needs GPU-host smoke test |
| Real Patram vLLM adapter | PARTIALLY COMPLETE | Adapter tests only | BLOCKED | No endpoint; readiness treats configured URL as real before actual probe |
| Heuristic/mock adapter | COMPLETE | Tested | Yes, as mock only | Must never be represented as Patram performance |
| Native PDF text and rendering | COMPLETE | Project tests | Local library available | Complex/scanned PDFs depend on OCR path |
| Independent OCR engines | PARTIALLY COMPLETE | Detection/adapter tests | NOT VERIFIED; none installed | Reader helper exists, but VerificationAgent only detects/reports the engine; it does not call OCR to independently read fields |
| Evidence and crop verification | PARTIALLY COMPLETE | Project tests | Local test fixtures | Evidence may derive from correlated/native text and is not independent proof |
| Risk and decision policy | COMPLETE | Project tests | Simulated benchmark only | Acceptance thresholds need real model calibration |
| Security scanning | PARTIALLY COMPLETE | Some tests; YARA package present | YARA available, ClamAV not established | Optional scanners and prompt quarantine ordering need fixes |
| Dataset adapters | PARTIALLY COMPLETE | Unit tests | Dataset downloads/evaluation not verified | Adapters do not prove data is installed/licensed or benchmarked |
| StressBench benchmark | COMPLETE as simulated | Benchmark artifacts present | Simulated only | Test-set N=80; no real Patram result |
| Docker deployment | PARTIALLY COMPLETE | Not run | NOT VERIFIED | Docker unavailable per docs; no image build evidence |
| GitHub Actions CI/CD | NOT IMPLEMENTED in checked tree | N/A | NOT VERIFIED | No workflows found; branch name is not evidence of CI |

The “15 layers” phrase in development notes is not a verified deployed architecture: code is grouped into modules and workflow stages, not fifteen separately runtime-enforced layers. The pipeline has seven named agents/components, coordinated deterministically in a fixed sequence.

## Backend and API

Routes found include health, readiness/status, upload/list/get/page/crop/report/delete, security event and prompt-test, extraction, verification/results/evidence, review list/decision, evaluation run/results, and dashboard summary. Routes exist in source; local tests cover selected behaviors. `/health` is liveness only. Readiness does not guarantee endpoint model identity: vLLM readiness checks `/v1/models` availability and returns listed IDs but does not require the configured model ID to appear. In auto mode a configured endpoint is marked real before a successful readiness probe; inference can then fail with a clear adapter error.

SQLite enables foreign keys and WAL in the connection hook and includes an additive `execution_mode` migration. Human review is persisted. No independent retention scheduler was found in the inspected code. Authentication is conditional on `API_KEY` / `REVIEWER_API_KEY`; empty defaults mean no enforcement. Review listing, prompt-test, and evaluation/dashboard endpoints are not protected by those dependencies. Upload reads all bytes before checking size.

## Agent workflow

The orchestrator runs Security → Understanding → Security text scan → Extraction → Verification → Risk → Decision. Each component consumes outputs from earlier components, but routing/retry is fixed rather than dynamic. There is no unrestricted tool execution apparent in this architecture. A key security defect is that prompt-injection quarantine after understanding does not return early; extraction still executes. File-gate quarantine does stop early. Human review exists as a persisted API/UI workflow.

## Tests, benchmark and datasets

Actual command: `python -m pytest -q` → **45 passed, 2 warnings, 13.52s**. Warnings are Starlette multipart and AnyIO deprecations. Coverage was not measured. Frontend production build passed; no separate TypeScript check script exists in `package.json`. Browser-based E2E was not run.

`results/latest_benchmark.json` identifies `heuristic_test_only`, `SIMULATED_RESULTS`, test N=80 and development calibration N=40. Its E5 summary reports 0 silent errors, 100% accepted-answer accuracy, 30% coverage, 56.25% review, 10% abstention, 3.75% quarantine, and ECE 0.3699. These are results for the project's simulated extractor pipeline only. The 100% accuracy denominator is accepted outputs; overall exact-match accuracy is 40%. They are not real Patram inference metrics. Calibration metadata says thresholds were selected using the development split, not the test split; independent implementation review of every metric formula was not completed in this pass.

Dataset adapters exist for FUNSD, SROIE, CORD, DocVQA, XFUND, IndicDLP and Patram-Bench. The repo status says third-party datasets have not been downloaded/evaluated; no large downloads were attempted. Adapter presence is not evidence of access, license compliance, annotation quality, or evaluation.

## Critical issue ranking

1. **P0 — Injection quarantine ordering.** Fixed in this update: return immediately after the post-understanding scan and added a regression test proving extraction is not called. Keep this test as a security gate.
2. **P1 — Upload body unbounded before validation.** Stream to a bounded temporary file or read in chunks and stop at max+1 bytes; clean partial files on error.
3. **P1 — Security controls disabled by empty-key defaults.** Require credentials outside explicit development mode, and protect review decisions and other sensitive endpoints consistently.
4. **P1 — No CI workflow.** Add PR checks with required failures blocking merges, then verify an actual GitHub run.
5. **P1 — Real Patram not exercised.** Obtain access and run a GPU/endpoint smoke test against a pinned revision.
6. **P1 — Secondary OCR unavailable here.** Install and validate one supported engine in the target deployment environment; expose failures clearly.
7. **P2 — Correlated verification sources.** The heuristic and independent reader can both use PDF text; require image OCR or explicitly downgrade independence.
8. **P2 — Endpoint readiness is permissive.** Confirm the configured model is listed and expose probe result separately from hardware/auth readiness.
9. **P2 — No resource/queue bounds validated.** Add page, pixel, concurrency and request queue limits before production use.
10. **P2 — Frontend bundle warning and no E2E.** Code-split heavy chart/page modules and add browser smoke coverage when deployment target is known.

## Deployment verdict

**BLOCKED BY ENVIRONMENT** for real Patram validation. The local app is suitable for a clearly labelled MVP demo using heuristic mode; it is not production-ready. GitHub CI is absent in this checkout, and no remote workflow run was checked.

