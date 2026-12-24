# Patram Inference Service Architecture

## Flow

```text
PatramGuard backend
    -> authenticated HTTPS /v1/chat/completions
    -> standalone inference_service
    -> lazy Patram model load
    -> image + prompt inference
    -> OpenAI-compatible structured response
    -> backend strict validation
    -> OCR/evidence verification
    -> risk and decision policy
```

## Service components

- `inference_service/config.py` — explicit disabled/local configuration, request limits and concurrency.
- `inference_service/runtime.py` — lazy model lifecycle: `STARTING`, `MODEL_LOADING`, `READY`, `UNAVAILABLE`, `FAILED`.
- `inference_service/app.py` — health, readiness, authenticated model listing and image-bearing completion endpoint.

## Safety controls

- No model load at application import time.
- Service API bearer authentication is required when the service key is configured.
- The default service mode is `disabled`.
- Remote image URLs are rejected; only bounded data-image inputs are accepted to avoid SSRF.
- Request, prompt and image byte limits are enforced.
- Concurrency is bounded with a semaphore.
- Model ID must match the configured identifier.
- Model response is returned as raw assistant content for the existing strict backend validator.
- Service logs do not include tokens or document contents.
- No fabricated fallback is present.

## Validation boundary

The service was tested with disabled-mode health, readiness, authentication, request validation and model identity tests. The model was not loaded because the current host lacks GPU, memory and authenticated access. Runtime timeout is bounded at the HTTP request layer; a production deployment should additionally isolate the model process or use a supervised vLLM worker for forcible cancellation.
