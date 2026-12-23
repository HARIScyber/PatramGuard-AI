# Real-Time Performance Audit

No real Patram service was available, so real inference latency and GPU utilization are **not measured**. The project benchmark's tiny latencies are simulated and must not be used for production capacity estimates.

| Problem | Root cause | Impact | Detection | Solution | Priority |
|---|---|---|---|---|---|
| Cold model startup | 7.8B weights/custom code load | Long initial unavailability | startup duration, readiness | warm service before traffic; readiness only after model load | P1 |
| GPU memory pressure | BF16 weights plus vision/context/KV cache | OOM or reduced concurrency | peak VRAM and OOM metrics | profile exact image/context/concurrency; cap batches; choose validated GPU | P1 |
| Concurrent requests | No queue/worker bounds verified | Memory contention, tail latency | queue depth, p95/p99 | bounded queue and semaphore; reject overload predictably | P1 |
| Large PDFs | PDF rendering and up to four images in adapter | Truncation, CPU/memory cost, missed pages | page count and processed-page audit | explicit page limit/chunking and user-visible coverage | P1 |
| High-resolution images | Large base64 payload and vision preprocessing | Request size, memory and timeout growth | dimensions/bytes and preprocess timings | pixel cap and safe resizing while retaining evidence coordinates | P1 |
| Long context | 32k model context; OCR/text added to prompt | KV-cache cost and truncation | token estimate and input length | bound text; summarize only with auditable provenance; preserve per-page calls | P1 |
| Timeout/network/service restart | Remote dependency | Failed extraction or duplicate work | request ID, error code, endpoint metrics | bounded retries only for transient errors; idempotency and circuit breaker | P1 |
| Inconsistent/invalid JSON | Generative output | Parse failure or unsupported values | schema validation and parse-failure metric | strict schema validation, bounded repair/retry, then abstain | P1 |
| OCR latency | OCR engine startup/call per page | Increased end-to-end latency | stage timing | persistent worker/model instance and bounded parallelism | P2 |
| Repeated verification | Independent/crop reads repeat inference/OCR | Cost and latency increase | per-stage timing/call count | reuse safe cached page transforms; do not skip independent evidence checks | P2 |
| Memory leaks | Long-lived model/OCR workers | Degradation over time | RSS/VRAM trend and soak tests | soak test, worker recycle policy and resource telemetry | P2 |

Recommended measurements: cold/warm p50/p95/p99; page count, image dimensions, input tokens, queue wait, GPU peak, RSS, OCR and each verification call; timeout/error rates; cost per document. Apply explicit maximum bytes, pages, pixels, tokens, concurrency and queue depth. Add warm-up and live readiness checks. No caching of private document outputs without access controls and retention policy.

