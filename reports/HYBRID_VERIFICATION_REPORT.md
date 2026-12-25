# Hybrid verification | 25 December 2026

**BLOCKED for real Patram plus OCR.** Shared components were exercised with the fallback. Pytest passed 105 tests. TypeScript initially found a duplicate ReviewItem evidence declaration introduced during this change (TS2300/2687/2717). Removing the redundant optional declaration restored a passing type check and build.

The document workflow screens files, renders pages, collects native and CPU OCR text separately, scans text, extracts fields, checks evidence, calculates risk, and records decisions. Repeated OCR is cached per page. A scan read by the heuristic and checked against the same OCR source cannot be accepted as independently verified. Exact amount and identifier checks avoid fuzzy digit agreement.

Verification JSON now contains normalized value, nullable Patram prediction, confidence when supplied, OCR value and line confidence, disagreement and verification status. Field evidence carries page, text and available bounds. Model responses are retained without the earlier 8,000-character truncation. The results UI displays status, OCR, risk, review state and audit history. Reviews show the printed text, conflicts and resolution time. Historical rows may have no new status.

VERIFIED describes a policy acceptance. NEEDS_REVIEW, MISSING_EVIDENCE, FAILED_VERIFICATION, CONFLICTING_EVIDENCE and PROCESSING_ERROR explain other outcomes. Human review records remain separate. No genuine model agreement rate, GPU behavior or live browser session was verified.
