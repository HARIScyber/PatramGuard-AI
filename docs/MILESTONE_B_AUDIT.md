# Milestone B Audit

**Date:** 2026-12-24  
**Branch:** `phase5/ocr-verification-and-ci`  
**Starting commit:** `b48bc985fdcd13d6752f7286f55dfaf8e2219999`  
**Scope:** Milestone B only. Milestones C through G were not started.

## Baseline

The working tree already contained uncommitted Milestone A and earlier hardening changes. They were preserved. Before this milestone, authentication was static environment-key-to-principal mapping and rate/job controls were process-local.

## Implemented architecture

- Added `user_accounts`, `credentials` and `authentication_events` tables with additive `create_all` migration safety.
- Added high-entropy opaque credentials. Only SHA-256 hashes and short prefixes are persisted; plaintext tokens are returned once at issuance/rotation and are never returned by list APIs.
- Added credential expiry, revocation, rotation, user active/disabled status and authentication success/failure audit events.
- Added administrator lifecycle APIs under `/api/v1/admin/credentials` and `/api/v1/admin/users/{user_id}/status`.
- Updated protected routes to use DB-backed principal dependencies instead of duplicate static-key checks.
- Retained legacy environment keys as an explicit compatibility/bootstrap path; production requires `AUTH_BOOTSTRAP_ADMIN_KEY` or legacy `ADMIN_API_KEY` to bootstrap administrator access.
- Added Redis-backed atomic sliding-window rate limiting with per-credential keys.
- Added Redis-backed global and per-user job admission/concurrency counters with TTL-based recovery.
- Added explicit `REQUIRE_DISTRIBUTED_CONTROLS` fail-closed behavior; development can fall back to local in-process controls when Redis is absent.
- Added per-user local queue/concurrency limits and processing wait timeout.

## Tests added

`tests/test_identity_and_resource_controls.py` now covers:

- Hashed credentials.
- Credential expiry.
- User disable/enable lifecycle.
- Credential revocation and rotation.
- Admin API issuance and opaque-token use on document APIs.
- Invalid authentication and existing API compatibility.
- Cross-user document access.
- Reviewer assignment and reviewer identity boundaries.
- Redis outage fallback and strict fail-closed behavior.
- Shared Redis rate-limit behavior using a controlled backend.
- Per-user queue isolation.
- Queue saturation and processing wait timeout.

## Validation

Command:

```text
python -m pytest -q
```

Result:

```text
74 passed, 1 warning in 36.58s
```

Additional checks:

- `python -m compileall -q backend tests`: passed.
- `python -m bandit -r backend -ll`: no issues identified.
- `python scripts/secret_scan.py`: clean, 0 potential secrets.
- `python -m pip_audit -r requirements.txt --cache-dir .audit-cache`: one known vulnerability, `pillow 13.0.0 / CVE-2026-137940`; no fix version reported.

## Known limitations

1. No live Redis service is available in this environment. Distributed behavior is tested with controlled Redis doubles; live multi-worker validation remains required.
2. Redis job-counter recovery uses TTLs. Production should validate crash/restart behavior and consider a dedicated task queue/lease model for stronger worker ownership and cancellation.
3. Legacy static environment credentials remain supported for compatibility/bootstrap. They are not a replacement for credential lifecycle management and should be removed after controlled migration.
4. The API does not yet expose self-service credential recovery or an external identity provider/OIDC integration.
5. Authentication audit events do not include request IP/device metadata because the current dependency boundary does not pass request context.
6. Pillow remains unresolved from the dependency scan.

## Completion decision

**Milestone B implementation: complete and regression-tested locally.**

**Production distributed-security validation: incomplete** until a live Redis deployment, multi-worker test, crash recovery test and credential migration rehearsal are executed. Milestone C was not started. Recommended next milestone is C only after user approval and after resolving or accepting the Redis validation limitation.
