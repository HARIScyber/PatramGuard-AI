# Real Document End-to-End Report

**Date:** 2026-12-24
**State:** `BLOCKED — no genuine model or external OCR execution`

The required six-document workflow has not been run. Although demo PDFs/images exist, using them in the pipeline's heuristic mode would not satisfy genuine Patram inference. No authorized GPU endpoint is configured and no external OCR executable is installed locally. The synced `c852285` checkout contains auth/ownership/resource controls and OCR integration, but those live paths still need Colab execution evidence.

| Case | Upload/auth | OCR | Genuine Patram | Evidence/decision/persistence | Result |
|---|---|---|---|---|---|
| Receipt | Not run | Not run | Not run | Not run | Blocked |
| Invoice | Not run | Not run | Not run | Not run | Blocked |
| Multi-page PDF | Not run | Not run | Not run | Not run | Blocked |
| Low-quality document | Not run | Not run | Not run | Not run | Blocked |
| Contradictory document | Not run | Not run | Not run | Not run | Blocked |
| Malformed document | Not run | Not run | Not run | Not run | Blocked |

No output in this report should be interpreted as an execution result. The full test matrix can begin after an authorized GPU endpoint and real OCR engine are available.
