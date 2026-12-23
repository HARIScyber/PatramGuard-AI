# PatramGuard AI — Architecture

## 15-Layer System Architecture

```mermaid
flowchart TD
    UI["Layer 1: React + Vite Dashboard (7 Pages)"] --> API["Layer 2: FastAPI REST API & Deterministic Orchestrator"]
    API --> ING["Layer 3: Document Ingestion (Magic Bytes, SHA-256, PDF Structure)"]
    ING --> SEC["Layer 4: File Security (ClamAV adapter, YARA-python, Quarantine)"]
    SEC -->|BLOCKED / QUARANTINED| AUDIT["Layer 14: SQLite Audit & Security Events"]
    SEC -->|SAFE / WARNING| PREP["Layer 5: PyMuPDF Rendering & OpenCV Preprocessing / Quality"]
    PREP --> AISEC["Layer 8: Prompt-Injection Scan & Nonce-Delimited Isolation"]
    AISEC --> MODEL["Layer 6: Patram 1.5 - 7B Adapter (transformers / vLLM / labelled mock)"]
    MODEL --> EXT["Layer 7: Structured Extraction (Pydantic + Page + BBox + Evidence)"]
    EXT --> VER["Layer 9: Verification (Independent Reader + Validators + Crop Re-Read)"]
    VER --> RISK["Layer 10: Multi-Factor Risk Scoring & Dev-Split Calibration"]
    RISK --> PRIV["Layer 11: PII Detection (Presidio/Regex) & Masking"]
    PRIV --> DEC["Layer 12: Decision Engine (ACCEPT / SEND_FOR_REVIEW / ABSTAIN)"]
    DEC --> EXP["Layer 13: Explainability (Codes, Reasons, Crops, Risk Breakdown)"]
    EXP --> AUDIT
    AUDIT --> EVAL["Layer 15: E1–E5 Benchmark Runner, Risk-Coverage & Reports"]
```

## Controlled 7-Agent Design

All agents are deterministic, testable Python classes coordinated by `PatramGuardOrchestrator` (`backend/agents/orchestrator.py`) with zero unbounded autonomous loops:

1. **SecurityAgent** (`backend/agents/security_agent.py`): File gate (validation, ClamAV, YARA, PDF active content), visible/hidden prompt-injection scan, and quarantine isolation.
2. **UnderstandingAgent** (`backend/agents/understanding_agent.py`): PyMuPDF rendering & line bbox extraction, tiny/white hidden text detection, OpenCV blur/skew/denoise/CLAHE preprocessing, and composite quality grading.
3. **ExtractionAgent** (`backend/agents/extraction_agent.py`): Invokes `PatramClient` behind nonce-fenced `<UNTRUSTED_DOCUMENT_DATA_...>` delimiters.
4. **VerificationAgent** (`backend/agents/verification_agent.py`): Independent reading (`independent_reader.py`), format + cross-field validation (`field_validator.py`), evidence grounding + confusable chars + contradiction detection (`evidence_checker.py`), and spatial crop re-reading (`crop_verifier.py`). Tracks `shared_model` honestly.
5. **RiskAgent** (`backend/agents/risk_agent.py`): Multi-factor risk score combining image quality, disagreement, crop mismatch, missing evidence, validation failures, confusable characters, security alerts, and field criticality multiplier. Model self-reported confidence plays only a minor tie-breaker role.
6. **DecisionAgent** (`backend/agents/decision_agent.py`): Applies policy rules returning `ACCEPT`, `SEND_FOR_REVIEW`, or `ABSTAIN`, attaches PII flags & masked values, and stores explainability codes/reasons.
7. **OrchestratorAgent** (`backend/agents/orchestrator.py`): Coordinates stages, enforces quarantine gate before model inference, captures per-stage timings, and returns full audit trail for SQLite persistence.

## Data Persistence (SQLite / SQLAlchemy)
Tables in `backend/database/models.py`:
- `documents`, `pages`, `extracted_fields`, `review_items`, `security_events`, `audit_logs`, `evaluation_runs`
- Human reviewer decisions in `review_items` are stored strictly separately from `extracted_fields.decision`.

## Key API Endpoints
- `GET /health`
- `GET /api/v1/system/status`
- `POST /api/v1/documents/upload`
- `GET /api/v1/documents`
- `GET /api/v1/documents/{document_id}`
- `GET /api/v1/documents/{document_id}/pages/{page_number}`
- `GET /api/v1/documents/{document_id}/crops/{crop_name}`
- `DELETE /api/v1/documents/{document_id}`
- `POST /api/v1/documents/{document_id}/extract`
- `POST /api/v1/documents/{document_id}/verify`
- `GET /api/v1/documents/{document_id}/results`
- `GET /api/v1/documents/{document_id}/evidence`
- `GET /api/v1/security/events`
- `POST /api/v1/security/prompt-test`
- `GET /api/v1/reviews`
- `POST /api/v1/reviews/{review_id}/decision`
- `POST /api/v1/evaluation/run`
- `GET /api/v1/evaluation/results`
- `GET /api/v1/dashboard/summary`
