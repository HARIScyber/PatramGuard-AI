# Security Remediation Report

## Completed

- Bounded upload reads and SHA-256 hashing.
- Extension, MIME, magic-byte, image dimension/pixel and PDF page checks.
- Security/quarantine gate remains before model inference.
- Production startup fails closed if user, reviewer or administrator credentials are missing.
- Document ownership is stored and enforced on upload, read, page/crop/report, extraction and verification routes.
- Reviewer actions require reviewer credentials and bind attribution to the authenticated reviewer subject.
- Administrator-only operations include deletion, evaluation, dashboard, security events and prompt testing.
- Authorization failures are logged without logging credentials.
- Redis-backed per-credential rate limits, global/per-user job admission, authentication-failure throttling, bounded job admission and cooperative deadlines are active. Development fallback remains process-local when strict distributed controls are disabled.
- Database-backed credential lifecycle is active: opaque hashed credentials support expiry, revocation, rotation, user status and authentication audit events. Legacy environment keys remain only as a compatibility/bootstrap path.
- Malformed clean documents produce `INVALID_DOCUMENT`; oversized and unsupported uploads produce structured codes.
- Temporary generated artifacts are removed after understanding/decode failures.

## Scan results

- Bandit: no issues identified in `backend`, `evaluation` and `scripts`.
- Secret scan: 0 potential secrets.
- pip-audit: `pillow 13.0.0` flagged as `CVE-2026-137940`; the current result reports no fix version.
- npm install: completed, but npm reported 1 moderate and 1 critical frontend vulnerability. A detailed npm audit request could not reach the registry from this environment.
- Docker: daemon unavailable; container scan not verified.

## Residual risks

1. Live Redis was not available in this environment. Multi-worker or multi-instance behavior still requires deployment validation, including crash recovery and fail-closed behavior.
2. Legacy static environment credentials remain supported for compatibility/bootstrap; they must be migrated and removed through a controlled operational rollout.
3. Existing legacy documents with no owner are inaccessible to normal users; administrator migration/reconciliation is required.
4. Pillow remains unresolved until a compatible patched release is confirmed by the advisory source. The application does not use `ImageMath`, rejects TIFF, and applies image resource bounds.
5. CI workflow exists but has no observed remote run; action references are tags rather than reviewed immutable SHAs.
6. No browser-level authentication/ownership tests or production reverse-proxy/HTTPS validation exists.
7. The credential API is not an external identity provider: there is no OIDC integration, self-service recovery or IP/device metadata in authentication events.
