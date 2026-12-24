# Patram Integration Report

## Target

`bharatgenai/Patram1.5-7B`

## Adapter state

The adapter supports explicit Transformers and OpenAI-compatible vLLM modes plus explicitly labelled `mock_test_only` and `heuristic_test_only` modes. It does not silently convert a failed real-model request into a mock response. API status and frontend banner expose the active execution mode.

## Local verification

`python scripts/verify_real_patram.py` ran successfully as a readiness check and returned:

- `STATUS: BLOCKED` (current run exit code 1).
- No CUDA GPU detected.
- 7.74 GB system RAM, 0.74 GB available, below the reported 16 GB recommendation.
- No `HF_TOKEN` configured for the gated model repository.
- No trusted `PATRAM_ENDPOINT_URL` configured.

No real Patram document inference, model revision validation, latency measurement or real-model benchmark is claimed.

## Required next validation

Use an authorized GPU or trusted vLLM endpoint, configure credentials through a secret manager, verify the exact model revision and endpoint `/v1/models`, run the supplied smoke documents, and preserve the resulting execution-mode, revision, request ID and latency evidence separately from simulated results.
