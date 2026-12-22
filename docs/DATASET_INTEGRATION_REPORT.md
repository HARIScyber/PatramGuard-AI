# PatramGuard AI — Dataset Integration Report (Phase 3)

**Verified Date:** 2026-12-22 22:53 IST

## Adapter Architecture (`evaluation/datasets/`)
Implemented `BaseDatasetAdapter` with normalized `NormalizedSample` schema, SHA-256 content deduplication, missing-annotation checks, and metadata inspection across all 7 target datasets:

- `evaluation/datasets/base_adapter.py`
- `evaluation/datasets/funsd_adapter.py` (`nielsr/funsd`, rev `7e7eeeedd8`)
- `evaluation/datasets/sroie_adapter.py` (`jsdnrs/ICDAR2019-SROIE`, rev `bffe40c267`, CC-BY-4.0)
- `evaluation/datasets/cord_adapter.py` (`naver-clova-ix/cord-v2`, rev `7f0115a4b7`, CC-BY-4.0)
- `evaluation/datasets/docvqa_adapter.py` (`pixparse/docvqa-wds`, rev `a09d124cfd`, MIT)
- `evaluation/datasets/xfund_adapter.py` (`microsoft/xfund` — **HTTP 401 Unauthorized**)
- `evaluation/datasets/indicdlp_adapter.py` (`ai4bharat/indicdlp`, rev `7f23f6d856`, MIT, **`gated=auto`**)
- `evaluation/datasets/patram_bench_adapter.py` (`patrambench/patrambench` — **HTTP 401 Unauthorized**)

## Honest Download & Evaluation Status
- **No external third-party dataset archives were bulk-downloaded** into the repo to respect licenses, disk constraints, and redistribution rules.
- All current measured benchmark numbers come strictly from **PatramGuard-StressBench** (`datasets/stress_tests/stress_bench_manifest.json`, 40 dev / 80 test synthetic samples) and are explicitly labelled `heuristic_test_only` / simulated extractor.
- Adapters are unit-tested using local temporary fixture directories (zero network flakiness, zero fabricated downloads).
