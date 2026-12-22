# PatramGuard AI — Phase 3 Forensic Audit

**Audit Date:** 2026-12-22 22:53 IST  
**Branch:** `phase3/hardening-eval-datasets` (branched cleanly from `main` @ `7172376`)  
**Repository:** `D:\Project A\PatramGuard-AI` (`F:\ChainSight AI` untouched)

## 1. Live Environment Recheck (Measured)

| Resource | Measured Value | Implications |
|---|---|---|
| OS | Windows 11 Pro 10.0.26300 | Local dev host |
| RAM | **7.83 GB total / 0.77 GB free** | Cannot load 14.45 GiB Patram 1.5 weights |
| CUDA GPU | **None** (`nvidia-smi` not found) | Cannot run local bf16 VLM inference |
| `HF_TOKEN` | Not set | `bharatgenai/Patram1.5-7B` (`gated=auto`, rev `02bef1fe7f...`) raw files return HTTP 401 |
| `PATRAM_ENDPOINT_URL` | Not set | No remote vLLM server configured |
| `bharatgenai/Patram1.5-7B` HF API | Public metadata OK, `gated=auto`, `apache-2.0`, sha `02bef1fe7f` | Model card & weights require HF token |

## 2. End-to-End Component Map

| Layer / Role | Actual File(s) | Execution Reality |
|---|---|---|
| FastAPI app & security headers | `backend/main.py` | Real |
| API routes (20 endpoints incl. `/report`) | `backend/api/{document,extraction,verification,review,evaluation}_routes.py` | Real |
| 7-agent orchestrator | `backend/agents/{orchestrator,security,understanding,extraction,verification,risk,decision}_agent.py` | Real, deterministic |
| Model adapter | `backend/model/{patram_client,model_loader,inference,mock_model}.py` | Real adapters (`transformers`/`vllm_endpoint`) with **no silent fallback**; local default `heuristic_test_only` |
| Ingestion & preprocessing | `backend/processing/{ingestion,pdf_processor,image_preprocessing,quality_assessment}.py` | Real (PyMuPDF + OpenCV) |
| Security & privacy | `backend/security/{malware_scanner,yara_scanner,prompt_protection,privacy,access_control}.py` | Real YARA/prompt/PII; ClamAV honestly `unavailable` |
| Verification | `backend/verification/{independent_reader,field_validator,crop_verifier,evidence_checker}.py` | Real; tracks `shared_model` flag |
| Risk & calibration | `backend/risk/{risk_scoring,calibration,thresholds}.py` | Real; dev-only calibration |
| Decision engine | `backend/decision/decision_engine.py` | Real (`ACCEPT`/`SEND_FOR_REVIEW`/`ABSTAIN`/`QUARANTINED`) |
| Persistence | `backend/database/{models,repository}.py` | Real SQLite (WAL, `foreign_keys=ON`, 7 tables) |
| Evaluation | `evaluation/{benchmark_runner,metrics,risk_coverage,failure_analysis,generate_report}.py` | Real runner on synthetic StressBench (simulated extractor) |
| Frontend (7 pages) | `frontend/src/{App.tsx,pages/*.tsx,components/*.tsx,services/api.ts}` | Real React + Vite + TS + Recharts |

## 3. Gaps Identified for Phase 3

| ID | Area | Gap Found | Target Phase |
|---|---|---|---|
| **P3-01** | Model Service Resilience | `VLLMEndpointAdapter` lacks jittered backoff, HTTP 429/502/503 differentiation, separate connect/read timeouts, request correlation IDs (`X-Request-ID`), and readiness probe (`check_endpoint_readiness`). | Phase C |
| **P3-02** | Dataset Adapters | No modular adapter layer under `evaluation/datasets/` for FUNSD, SROIE, CORD, DocVQA, XFUND, IndicDLP, and Patram-Bench with license/revision/split/integrity validation. | Phase D |
| **P3-03** | Verification Provenance | `VerificationOutcome` tracks `shared_model`, but lacks explicit `verifier_model_id`, `ocr_engine`, `evidence_source`, and `correlated_error_limitation`. | Phase E |
| **P3-04** | Verification Status Script | `scripts/verify_real_patram.py` prints free text rather than exact standardized status token: `REAL_MODEL_VERIFIED`, `BLOCKED`, or `FAILED`. | Phase B |
| **P3-05** | Benchmark Granularity | `evaluation/benchmark_runner.py` lacks per-field breakdown, p50/p95 latency percentiles, and explicit separation of synthetic vs real vs public datasets. | Phase H |
| **P3-06** | Adversarial Security Tests | Need dedicated `tests/test_security_adversarial.py` covering all 13 security cases (JS PDF, white-on-white injection, path traversal, malformed uploads, API auth enforcement, secret leakage, unauthorized report/preview). | Phase G |
| **P3-07** | Model Error Recovery Tests | Need dedicated tests for HTTP 429, 500/502/503 capacity errors, 401/403 non-retry, invalid JSON schema, and correlation IDs. | Phase C |
| **P3-08** | Live Dataset Access Truth | `microsoft/xfund` and `patrambench/patrambench` returned HTTP 401 Unauthorized; `ai4bharat/indicdlp` is `gated=auto`. Must record accurately in `dataset_registry.json`. | Phase D |

## 4. Prioritized Execution Plan
1. **Phase B–C:** Harden `VLLMEndpointAdapter` (connect/read timeouts, jittered backoff, HTTP 429/500/502/503 vs 401/403, `request_id`, readiness check) & update `scripts/verify_real_patram.py` to emit `REAL_MODEL_VERIFIED` / `BLOCKED` / `FAILED`.
2. **Phase D:** Create `evaluation/datasets/` with `base_adapter.py` and 7 dataset adapters + `datasets/benchmark/README.md` + `docs/DATASET_INTEGRATION_REPORT.md`.
3. **Phase E–F:** Enrich `VerificationOutcome` provenance fields and add adversarial verification tests (0/O, 1/I/l, missing digits, altered dates, contradictions, multi-page inconsistency, hidden instructions).
4. **Phase G:** Add `tests/test_security_adversarial.py` + `docs/PHASE3_SECURITY_TEST_REPORT.md`.
5. **Phase H:** Add per-field breakdown & p50/p95 latency to `evaluation/benchmark_runner.py`, re-run, generate `docs/PHASE3_BENCHMARK_REPORT.md` and `docs/PHASE3_FAILURE_ANALYSIS.md`.
6. **Phase I–J–K:** Run full pytest, bandit, secret scan, `verify_real_patram`, frontend `tsc` + `vite build`, write `docs/REAL_PATRAM_INFERENCE_REPORT.md` and `docs/PHASE3_FINAL_AUDIT.md`, update root audit docs.
