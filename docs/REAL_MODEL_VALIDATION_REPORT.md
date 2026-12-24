# Real Model Validation Report

## Result

**No genuine Patram inference was executed in this sprint.**

The current machine has no CUDA GPU, insufficient RAM, no authenticated HF CLI session and blocked HTTPS connectivity to Hugging Face. No model weights were downloaded and no mock result was counted as real.

## Prepared infrastructure

- Standalone authenticated inference service under `inference_service/`.
- Lazy model lifecycle and readiness states.
- Image-only data URI input validation.
- Request/image/prompt limits.
- Bounded concurrency and HTTP timeout.
- OpenAI-compatible response shape for the existing backend adapter.
- Existing backend local worker remains hard-timeout isolated.
- Standalone one-image smoke test: `scripts/run_patram_smoke_test.py`.

## Required real evidence

On an authorized GPU host or trusted vLLM endpoint, capture:

- Model ID and exact revision.
- GPU name and VRAM.
- Inference timestamp and latency.
- Input document identifier without publishing confidential content.
- Actual model response.
- Strict response-validation result.
- OCR comparison and evidence-grounding result.
- Final review/accept/abstain decision.

Until those artifacts exist, the project remains `LOCAL_MVP` and Milestone C is not complete.
