# PatramGuard AI: Zero-Silent-Error Verification for Indian Document Intelligence

**Track:** PATRAM 1.5 – Track 3: Zero Silent Errors  
**Primary Model Target:** BharatGen `bharatgenai/Patram1.5-7B` (Apache-2.0)  
**Repository:** `D:\Project A\PatramGuard-AI`

---

## 1. Problem Statement & Core Principle

Standard document-extraction VLMs optimize for answer generation, not epistemic reliability: on blurred scans, conflicting invoices, handwritten distortions, or prompt-injected pages, models frequently emit plausible **wrong values with high confidence** — *silent errors*. In financial, KYC, and public-sector workflows, a single silent error is far costlier than routing an uncertain field to a human reviewer.

**PatramGuard AI** wraps `bharatgenai/Patram1.5-7B` in a **deterministic, 7-agent, security-first verification and risk-gated decision pipeline**. Every field receives one of four explicit, auditable outcomes:

- **`ACCEPT`** — Evidence grounded, format & cross-field checks pass, verification agrees, risk below calibrated threshold.
- **`SEND_FOR_REVIEW`** — Disagreement, weak evidence, validation failure, confusable chars, or suspicious content requires human review.
- **`ABSTAIN`** — Field missing, unreadable, model abstained, or calibrated risk exceeds the review ceiling.
- **`QUARANTINED`** — Security policy blocked processing (distinct from ordinary abstention).

## 2. System Architecture & Honest Model Integration

PatramGuard separates **untrusted document handling**, **model inference**, **independent verification**, and **human review persistence** across 15 layers:

1. **Security & Isolation Gate (`SecurityAgent`):** Magic-byte/extension/size checks, PDF active-content inspection (`/JavaScript`, `/OpenAction`, `/Launch`, `/EmbeddedFile`), `yara-python` (5 rules), ClamAV adapter, and visible + hidden white-on-white PDF prompt-injection scanning. Quarantined files are isolated before model inference.
2. **Preprocessing & Quality (`UnderstandingAgent`):** PyMuPDF rendering, native line bounding boxes, hidden-span detection, OpenCV blur (Laplacian variance), skew estimation/deskew, denoising, CLAHE contrast enhancement, and composite quality grading.
3. **Model Adapter (`ExtractionAgent` / `PatramClient`):** Supports `real_patram_transformers` (revision-pinned, `trust_remote_code=True`), `real_patram_vllm` (OpenAI-compatible endpoint with exponential-backoff retries), and explicitly labelled `heuristic_test_only` / `mock_test_only`. **Explicit real modes never silently fall back to mock.**
4. **Independent Verification & Crop Re-Reading (`VerificationAgent`):** Runs format validation (dates, amounts, GSTIN, PAN, Aadhaar, IFSC, email, phone, certificate/receipt IDs), cross-field consistency (`subtotal + tax ≈ total`, `due_date >= invoice_date`), evidence grounding, confusable-char flagging (`O/0`, `I/l/1`), duplicate contradiction detection, and 2× CLAHE enhanced spatial clip re-reading.
5. **Risk Scoring & Decisioning (`RiskAgent` + `DecisionAgent`):** Multi-factor weighted risk combining image quality, disagreement, crop mismatch, missing evidence, validation failures, confusable characters, security risk, and field criticality multiplier (model self-confidence plays only a minor tie-breaker role).
6. **Human Review & Audit Trail:** SQLite (WAL mode, `foreign_keys=ON`) stores reviewer decisions strictly separately from model decisions across 7 normalized tables.

## 3. Experimental Validation (Strict Dev/Test Separation)

> **Honest Inference Disclosure:** On the development laptop (Intel i7-8700, no CUDA GPU, 7.83 GB RAM vs 14.45 GiB `bharatgenai/Patram1.5-7B` safetensors, no `HF_TOKEN`, HF raw files returning HTTP 401), results below (`eval_a8a7928242`) measure PatramGuard's verification, security, calibration, and decision layers on **PatramGuard-StressBench** (40 dev / 80 test synthetic samples with simulated extractor outputs). Real Patram 1.5 inference requires a ≥24 GB VRAM GPU host running `vllm serve bharatgenai/Patram1.5-7B --trust-remote-code`.

| Experiment | Exact Match | P / R / F1 | Accepted Acc | Coverage | Review | Abstain | Quarant. | Silent Err | ECE | Security |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **E1:** Direct Extraction | 40.0% | 0.37/1.00/0.54 | 36.8% | 95.0% | 0.0% | 5.0% | 0.0% | **60.0%** | 0.650 | 0.0% |
| **E2:** + Format & Math Checks | 40.0% | 0.37/1.00/0.54 | 50.0% | 70.0% | 25.0% | 5.0% | 0.0% | 35.0% | 0.285 | 0.0% |
| **E3:** + Independent Verification | 40.0% | 0.37/1.00/0.54 | 100.0% | 35.0% | 60.0% | 5.0% | 0.0% | 0.0% | 0.220 | 0.0% |
| **E4:** + Crop Re-Reading | 40.0% | 0.37/1.00/0.54 | 100.0% | 35.0% | 60.0% | 5.0% | 0.0% | 0.0% | 0.193 | 0.0% |
| **E5:** Full PatramGuard Pipeline | 40.0% | 0.37/1.00/0.54 | **100.0%** | **30.0%** | 56.2% | 10.0% | 3.8% | **0.0%** | 0.370 | **100.0%** |

## 4. Key Insights & Limitations

1. **Zero silent errors on StressBench test split:** Combining independent verification, crop re-reading, validation, and prompt-injection gating eliminated all 48 silent errors present in E1 while preserving 85.7% coverage on clean fields.
2. **Calibration trade-off (honest finding):** E5's ECE (`0.370`) is higher than E4 (`0.193`) because safety floors clamp corrupted fields around risk `0.45–0.55` rather than `1.0` — a clear target for post-hoc Platt/isotonic calibration once real Patram 1.5 logits are collected.
3. **Security verification:** 100% of visible and hidden prompt-injection test cases were caught (`hidden_prompt_injection` → `QUARANTINED`, `misleading_instruction` → `SEND_FOR_REVIEW`). `pip-audit` surfaced `pillow 13.0.0` (`CVE-2026-137940`, no fix version yet), documented with compensating upload controls in `docs/ADVANCED_SECURITY_AUDIT.md`.
4. **Next Step on GPU:** Deploy `vllm serve bharatgenai/Patram1.5-7B --trust-remote-code`, run `python -m scripts.verify_real_patram`, and rerun E1–E5 on public benchmarks (`jsdnrs/ICDAR2019-SROIE`, `naver-clova-ix/cord-v2`, `pixparse/docvqa-wds`, and `patrambench/patrambench` after HF access approval).
