# Patram 1.5 Real Model Audit

**Verdict: REAL_MODEL_BLOCKED** (no inference against the real model was performed during this audit).

## Verified model information

The official [Hugging Face model card](https://huggingface.co/bharatgenai/Patram1.5-7B) describes Patram 1.5 as a 7.8B image-text-to-text model, BF16, with 32,768-token context and custom code. It requires `trust_remote_code=True`; the card's tested Transformers stack is PyTorch 2.10.0 and Transformers 4.57.6. It requires accepting the repository's access conditions and using a token while gated. The model card documents Transformers and vLLM-compatible serving paths. These requirements differ from the project's older notes that imply access may remain unavailable or recommend a generic 24 GB GPU without workload-specific proof. Current official details must take precedence.

## Local environment observations

- Python packages: `torch`, `transformers`, `vllm`, PaddleOCR, RapidOCR and pytesseract were not importable.
- `nvidia-smi` was not found; CUDA GPU status is therefore unavailable in this runtime, consistent with project records.
- Project configuration has no endpoint URL or HF token reported in its status docs. No secret values were printed or inspected.
- Exact current RAM was not independently measured in this audit; prior recorded value is about 7.83 GB.
- The model's exact current commit SHA was not queried from the Hub in this pass. The project reports earlier SHA `02bef1fe7f`; it must be re-resolved and pinned before a real run.

## Adapter behavior

`auto` chooses a configured vLLM endpoint, local Transformers when readiness predicates pass, or labelled `heuristic_test_only`. Explicit `transformers` and `vllm_endpoint` modes raise adapter errors instead of silently falling back. Mock mode is clearly labelled. The endpoint adapter uses OpenAI-compatible chat completions and base64 `image_url` inputs, but actual compatibility with the current official server/model template remains unverified until a live smoke test. The readiness endpoint's configured-endpoint verdict does not itself prove that inference succeeds or that the requested model ID is served.

## Real execution test plan / results

Environment for all rows: Windows project host; no real model service, no CUDA runtime detected, no model dependencies installed. Model revision and measured latency: unavailable.

| Test | Expected result | Actual | Result |
|---|---|---|---|
| 1. Repository accessibility | Resolve official model metadata | Official card checked in browser; gated content requires accepted conditions | PARTIAL |
| 2. HF authentication | Authenticated model access | No token value checked; project status says not configured | BLOCKED |
| 3. Download/endpoint | Download or connect to real service | No token, endpoint or local dependencies | BLOCKED |
| 4. Service startup | Server reports startup complete | No GPU host/server | BLOCKED |
| 5. Health/readiness | Correct service and model are ready | Local app code exists; no live real-model endpoint | BLOCKED |
| 6. Text document understanding | Model answers from supported input | No inference | BLOCKED |
| 7. Single-page image | Structured image-grounded output | No inference | BLOCKED |
| 8. Multi-page PDF | Bounded page processing and extraction | PDF render path exists; real inference absent | BLOCKED |
| 9. Structured fields | Parseable requested schema | Parser/adapter code exists; real response absent | BLOCKED |
| 10. Unreadable input | Unclear/abstain behavior | Mock benchmark only | BLOCKED |
| 11. Missing information | Abstain, no fabrication | Mock benchmark only | BLOCKED |
| 12. Contradictions | Flag conflict or abstain | Guard tests/simulation exist | BLOCKED for real model |
| 13. Prompt injection | Treat document instructions as data; quarantine policy | Static detection exists; orchestration continues after text-scan quarantine | FAIL (software issue) |
| 14. Timeout/retry | Bounded retries for transient errors | Adapter code present; only tests, no real service | PARTIAL |
| 15. Full workflow | Verified decisions and evidence | Heuristic path tested, real path not | BLOCKED |

No latency, VRAM, memory or real model revision can honestly be reported for inference.

## Reproducible validation sequence

1. Accept model access conditions in the official HF page; provision a protected `HF_TOKEN` without printing it.
2. On a GPU host, record OS, Python, GPU model/VRAM, driver/CUDA, free RAM and disk. Install the exact official card's pinned/tested framework versions in a fresh environment.
3. Resolve and record the immutable model revision; download only after access succeeds.
4. Start the officially documented server command for that revision; save sanitized startup logs and `/v1/models` output.
5. Run `/health` and `/api/v1/system/readiness`; ensure served model ID matches configured ID.
6. Run a one-image smoke request using a public/non-sensitive fixture and retain request ID, model revision, latency and sanitized output.
7. Run the 15 cases above, then repeat through the complete application pipeline. Capture peak GPU memory and failure class.
8. Mark `REAL_MODEL_VERIFIED` only after successful actual inference and end-to-end checks; otherwise retain BLOCKED/PARTIALLY_VERIFIED.

