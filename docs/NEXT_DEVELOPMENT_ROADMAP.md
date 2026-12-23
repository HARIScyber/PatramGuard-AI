# Next Development Roadmap

Efforts are rough engineering estimates and depend on access to GPU, credentials and labelled data.

| Stage | Priority / effort | Tasks and dependencies | Acceptance criteria / deliverables | User involvement |
|---|---|---|---|---|
| 1. Fix current blockers | P0, 1–2 days | Halt post-scan quarantined docs; bounded upload; auth policy; regression tests; fixed Pillow | tests prove no extraction after quarantine; oversized upload bounded; auth behavior explicit; patched dependency audited | Approve deployment auth policy if public-facing |
| 2. Real Patram integration | P1, 1–3 days once access/GPU ready | Accept HF conditions; pin revision; configure GPU or trusted vLLM endpoint; run smoke sequence | Actual image inference recorded with revision, latency, GPU memory and sanitized output; no fallback | HF access/token, GPU/cloud account, endpoint/network credentials |
| 3. Verification improvements | P1, 3–5 days | Independent OCR path and evidence coordinates; correlate errors; test blur/skew/handwriting/confusables | Field-level evidence and disagreement tests; report false accepts/coverage on labelled set | Human-labelled document fields |
| 4. Agent workflow | P2, 2–4 days | Keep deterministic bounded orchestrator; add stage timeouts, retry rules, review states | Every stage has typed outcomes, bounded retries and audit trail; security halt test passes | Product decisions for review workflow |
| 5. CI/CD and deployment | P1, 2–4 days | PR workflows, scanners, required checks, hardened container; separate GPU workflow | Green GitHub run; branch protection requires checks; image scanned; no secrets in artifacts | GitHub repo/admin permissions; registry/deploy credentials if deployment wanted |
| 6. Real benchmarking | P1, 1–2 weeks | Authorized datasets, split audit, immutable run metadata, E1–E5 real-model evaluation | Independent final test, sample counts, CIs, denominators, failure analysis and resource metrics | Dataset access/licence approval and annotation review |
| 7. Hackathon preparation | P2, 2–4 days | Reproducible demo, polished evidence UI, concise write-up/video | Demo from clean setup; model mode visibly real or simulated; artifacts reproducible | Final narrative and recorded demo approval |

Recommended sequence: do Stage 1 before exposing the API; do Stage 2 only on a compatible GPU/endpoint; do not calibrate thresholds on the final test set; establish CI before merging further feature work.

