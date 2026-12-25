# Deployment review | 25 December 2026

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
