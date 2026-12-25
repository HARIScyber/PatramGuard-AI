# Application validation | 25 December 2026

**PARTIALLY COMPLETED.** This was functional, local validation of application controls, without penetration testing or vulnerability discovery. No external accounts or live services were targeted. A production security assessment remains outstanding.

## Authenticated workflow

FastAPI TestClient used a temporary SQLite database, a generated bootstrap value and API-issued short-lived user and reviewer credentials. This application authenticates requests using role-specific headers and has no interactive login flow. The new test exercised the actual routes, with fresh requests reading persisted results. No keys were exported.

The owner uploaded the conflicting PDF and requested invoice extraction. The application recorded the file check, document preparation, prompt scan, extraction, verification, risk and decision. RapidOCR ran on CPU in the integration environment. Patram did not run. The heuristic retained both 6400.00 and 5900.00. The reviewer received evidence and conflicts, corrected 6400.00 to 5900.00, accepted the printed invoice ID and rejected the earlier due date. Reads verified the three resolutions, original and corrected values, reviewer identity, timestamps and three audit events. A database failure fixture produced a generic 503. Re-resolving a completed review now returns a conflict. Stored originals are separate from reviewer actions. Reprocessing replaces field and review rows, so long-term revision history is still a deployment requirement.

## Functional coverage

| Area | Evidence | Limits |
|---|---|---|
| Authentication, ownership and roles | Existing tests for production configuration, missing or invalid credentials, lifecycle, owner and reviewer assignment. New positive authenticated workflow. | Expiry and ownership include component-level coverage. No external user or session testing. |
| File handling | Existing file type, MIME, image bounds, empty PDF, quarantine and prompt-stop regressions passed. | No new attack simulations or stress campaigns. |
| Processing | Existing queue, rate, concurrency, timeout and Redis fallback fixtures passed. Required distributed controls now require a configured Redis URL. | No live Redis deployment or saturation testing. |
| Logs and storage | Existing redaction test, repository pattern check, captured test logs, stored decisions and simulated database failure. | These checks do not cover every output, long-term retention, backup recovery or database outage. |
| Frontend | Results, review and audit views compiled. The rendering test covers initial status, tasks and benchmark labeling. | No browser login or hosted end-to-end test. |

See tests/test_review_workflow.py, tests/test_identity_and_resource_controls.py, tests/test_api_e2e.py and the master test ledger. Existing regression coverage does not establish comprehensive protection. A genuine model path, independent operational review and controlled deployment testing are still needed.

## Final checks

Default and RapidOCR suites each passed 113 tests with zero failures or skips. The integration run explicitly required OCR execution on the PDF and a nonempty OCR value, then verified all ten processing and review audit entries. The anonymous development path was exercised separately. No additional cross-account probing, oversized-load campaign or external scanning was performed.
