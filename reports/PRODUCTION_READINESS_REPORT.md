# Deployment review | 26 December 2026

## Release decision: blocked

The hosted build replaces HTTP Basic authentication with a password form for one trusted operator. It requires two independent runtime secrets; the admin API key is not a browser password. Follow the [existing-service migration](../docs/deployment_guide.md#deploy-the-web-workspace) before updating Render. Sessions live in one process, so multiple replicas are unsupported. A successful local build is not evidence of a successful cloud rollout.

| Release gate | Local evidence / remaining action |
|---|---|
| Access control | Hosted login, expiry, revocation, origin checks, credential separation and attempt limits tested with FastAPI TestClient. Verify real cookies over the Render HTTPS URL after deployment. |
| Frontend | Vite upgraded; npm audit reported zero vulnerabilities. Type-check, both workflow tests and the production build ran locally. The main JS bundle still exceeds the 500 kB warning threshold. |
| Repository security | Ruff, Bandit at medium severity or higher, configuration validation and the working-tree secret scanner passed. The scanner does not audit Git history, cloud settings or already disclosed credentials. Rotate those separately. |
| Python dependencies | The development requirements can still resolve to Pillow 13.0.0 ([CVE-2026-137940](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9)). CI and Docker use a temporary hash-pinned upstream fix via `requirements-release.txt`. Replace it with a patched stable release when available. Keep audits blocking. The local environment inherits incompatible NumPy, protobuf and PyTorch-related dependencies. |
| Delivery | The Actions workflow builds the hosted Docker image, signs in, tests invoice OCR and signs out. The Blueprint targets main after successful checks. The Docker daemon was unavailable locally. Require successful GitHub checks, the matching Render commit and a live smoke test before accepting traffic. |
| Data and model | Use only synthetic data until durable storage and restore are verified. This change does not validate GPU Patram inference or multi-user authorization. |

## Release hardening follow-up

The public Render URL returned a Basic authentication challenge during pre-release verification, despite a successful prior GitHub build. Treat the hosted release as unverified until the [rollout checks](../docs/deployment_guide.md#verify-a-rollout) pass against the intended commit and a real HTTPS sign-in is confirmed. No operator credentials are needed for the public check.

The application now supports PostgreSQL URLs, database-independent schema inspection, optional mandatory malware scans and dependency readiness. The CI container job exercises SQLite and PostgreSQL, including a synthetic database restore. None of these changes provision persistent storage, configure antivirus signatures, migrate customer records, enable multi-user identity or validate GPU inference.

## Deployment targets

| Environment | Assessment | Evidence |
|---|---|---|
| Local MVP | Ready for supervised synthetic examples | FastAPI, SQLite, CPU OCR, heuristic extraction, review and frontend checks passed locally. |
| Hackathon demonstration | Limited to the documented CPU workflow | Explicitly disclose the absence of official Patram output and the zero autonomous coverage of the scan set. |
| Controlled deployment | Not ready | Needs environment-specific integration, restore tests, authorization-aware UI and operational validation. |
| Production | Not ready | No production performance, resilience or model accuracy evidence. |

## Configuration and operations

- **Container.** Docker is unavailable here. The Dockerfile packages the backend and Python dependencies. It does not provision a Tesseract executable, optional RapidOCR environment, frontend or benchmark fixtures. Build and verify a complete runtime before deployment.
- **Configuration.** Settings load the project .env and default to local development. Configure production authentication, private storage, explicit allowed origins, reviewed model revision, backend adapter, thresholds and resource bounds for each environment. Serve through a managed HTTPS proxy. The Vite proxy is for development.
- **Identity.** API access uses user, reviewer and administrator credentials. The current browser client relies on development behavior. Validate protected access in the intended deployment, including evidence images and downloads. Keep secrets out of frontend builds.
- **Persistence.** SQLite uses WAL, foreign keys and additive startup schema updates. Establish versioned migrations and rollback procedures before a shared deployment. Mount durable database and storage paths together. Test coordinated backup, restore, retention and deletion for uploads, quarantines, crops, full model output, OCR text and audit records.
- **Capacity.** A configured Redis service is necessary for distributed coordination. Startup now rejects mandatory distributed mode without a URL. Test real Redis availability and worker limits. Default limits include 25 MB uploads, 20 PDF pages and 300 seconds of processing, with a 30-second OCR worker timeout. Validate end-to-end timeouts and memory under representative load.
- **Observability.** Health is a liveness check. Model readiness inspects prerequisites. Neither proves generation, database durability or OCR accuracy. Add operational alerts for unavailable dependencies, processing errors, latency, review queue growth and failed backups. Use privacy-aware log retention. Database operation failures now return a generic 503.

No public deployment, tunnel, paid infrastructure or Colab runtime was started. Review complete as a local configuration assessment. Operational acceptance remains outstanding.
