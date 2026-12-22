# PatramGuard AI — Phase 4 Dataset Evaluation Status

**Date:** 2026-12-22 IST

| Dataset | Repo ID | Live Access | License | Local Evaluation Status |
|---|---|---|---|---|
| FUNSD | `nielsr/funsd` | Public (`gated=False`, rev `7e7eeeedd8`) | verify original site | Adapter unit-tested on temp fixture; **not bulk-downloaded** |
| SROIE | `jsdnrs/ICDAR2019-SROIE` | Public (`gated=False`, rev `bffe40c267`) | CC-BY-4.0 | Adapter unit-tested on temp fixture; **not bulk-downloaded** |
| CORD v2 | `naver-clova-ix/cord-v2` | Public (`gated=False`, rev `7f0115a4b7`) | CC-BY-4.0 | Adapter unit-tested on temp fixture; **not bulk-downloaded** |
| DocVQA | `pixparse/docvqa-wds` | Public (`gated=False`, rev `a09d124cfd`) | MIT | Adapter implemented; **not bulk-downloaded** |
| IndicDLP | `ai4bharat/indicdlp` | `gated=auto` (rev `7f23f6d856`) | MIT | Blocked without `HF_TOKEN` |
| XFUND | `microsoft/xfund` | **HTTP 401 Unauthorized** | verify official repo | Blocked without HF auth |
| Patram-Bench | `patrambench/patrambench` | **HTTP 401 Unauthorized** | verify after approval | Blocked without HF auth/approval |
| PatramGuard-StressBench | Local (`datasets/stress_tests/`) | Local synthetic | MIT | **Evaluated** (40 dev / 80 test, strict split separation, simulated extractor) |

> **Honesty Rule:** No third-party dataset is claimed as evaluated because none were bulk-downloaded or run against live Patram 1.5 weights.
