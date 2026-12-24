"""Deterministic Orchestrator Agent coordinating the end-to-end PatramGuard workflow."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.agents.decision_agent import DecisionAgent
from backend.agents.extraction_agent import ExtractionAgent
from backend.agents.risk_agent import RiskAgent
from backend.agents.security_agent import SecurityAgent
from backend.agents.understanding_agent import UnderstandingAgent
from backend.agents.verification_agent import VerificationAgent
from backend.config import Settings, get_settings
from backend.model.patram_client import PatramClient
from backend.processing.ingestion import ValidationResult
from backend.processing.errors import DocumentProcessingError, invalid_document
from backend.risk.thresholds import RiskThresholds
from backend.schemas.models import ExtractionTask, SecurityStatus
from backend.verification.ocr_reader import read_image_with_ocr


class PatramGuardOrchestrator:
    """Coordinates all 7 specialised agents with strict policy gates and audit trails."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        patram_client: Optional[PatramClient] = None,
        thresholds: Optional[RiskThresholds] = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.patram_client = patram_client or PatramClient(self.settings)
        self.thresholds = thresholds or RiskThresholds.from_settings(self.settings)

        self.security_agent = SecurityAgent(self.settings)
        self.understanding_agent = UnderstandingAgent(self.settings)
        self.extraction_agent = ExtractionAgent(self.patram_client)
        self.verification_agent = VerificationAgent(self.settings)
        self.risk_agent = RiskAgent(self.thresholds)
        self.decision_agent = DecisionAgent(self.thresholds)

    def run_pipeline(
        self,
        document_id: str,
        file_path: Path,
        validation: ValidationResult,
        task: ExtractionTask = ExtractionTask.GENERAL,
        question: Optional[str] = None,
        requested_fields: Optional[List[str]] = None,
        deadline: Optional[float] = None,
    ) -> Dict[str, Any]:
        t_start = time.perf_counter()
        deadline = deadline or (time.monotonic() + max(1, self.settings.max_processing_seconds))
        audit_steps: List[Dict[str, Any]] = []

        def check_deadline() -> None:
            if time.monotonic() > deadline:
                raise DocumentProcessingError(
                    "PROCESSING_TIMEOUT",
                    "Document processing exceeded the configured time limit.",
                    http_status=504,
                )

        def cleanup_generated_artifacts() -> None:
            for folder in ("pages", "preprocessed", "crops"):
                for path in (self.settings.storage_path / folder).glob(f"{document_id}_*"):
                    try:
                        path.unlink(missing_ok=True)
                    except OSError:
                        pass

        # Step 1: File Security Gate
        t0 = time.perf_counter()
        security = self.security_agent.scan_file(file_path, validation)
        quarantine_path = None
        if security.quarantined:
            quarantine_path = self.security_agent.quarantine_file(file_path, document_id)
        audit_steps.append(
            {
                "agent": self.security_agent.name,
                "stage": "file_security_scan",
                "status": security.status.value,
                "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
                "details": f"alerts={len(security.alerts)}, quarantined={security.quarantined}",
            }
        )

        # If blocked/quarantined at file gate, halt extraction safely
        if security.status in (SecurityStatus.BLOCKED, SecurityStatus.QUARANTINED):
            return {
                "document_id": document_id,
                "status": security.status.value,
                "security": security,
                "quarantine_path": str(quarantine_path) if quarantine_path else None,
                "understanding": None,
                "model_name": self.patram_client.adapter.model_name,
                "execution_mode": self.patram_client.adapter.execution_mode.value,
                "is_mock_model": self.patram_client.adapter.is_mock,
                "raw_model_response": "Blocked by SecurityAgent before model inference.",
                "fields": [],
                "audit_steps": audit_steps,
                "total_latency_ms": round((time.perf_counter() - t_start) * 1000, 2),
            }

        # Step 2: Document Understanding & Preprocessing
        t0 = time.perf_counter()
        check_deadline()
        try:
            understanding = self.understanding_agent.analyze_document(file_path, document_id)
        except DocumentProcessingError:
            cleanup_generated_artifacts()
            raise
        except (ImportError, OSError, RuntimeError, ValueError, TypeError) as exc:
            cleanup_generated_artifacts()
            raise invalid_document() from exc
        audit_steps.append(
            {
                "agent": self.understanding_agent.name,
                "stage": "document_understanding_preprocessing",
                "status": "OK",
                "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
                "details": f"pages={understanding['page_count']}",
            }
        )

        extraction_pages = []
        page_ocr = {}
        for page in understanding["pages"]:
            if page.get("text", "").strip() or not page.get("image_path"):
                extraction_pages.append(page)
                continue
            check_deadline()
            started = time.perf_counter()
            page_number = page["page_number"]
            result = read_image_with_ocr(
                Path(page["image_path"]),
                self.settings.ocr_engine,
                timeout_seconds=min(self.settings.ocr_timeout_seconds, max(1, int(deadline - time.monotonic()))),
                tesseract_command=self.settings.ocr_tesseract_command,
            )
            page_ocr[page_number] = result
            text = result.text if result.available and not result.error and not result.error_code else ""
            lines = []
            for line in result.lines if text else []:
                bbox = None
                if line.bbox:
                    bbox = dict(zip(("x1", "y1", "x2", "y2"), line.bbox))
                    bbox.update(page_width=page["width"], page_height=page["height"])
                lines.append({"text": line.text, "bbox": bbox})
            extraction_pages.append({**page, "text": text, "lines": lines})
            audit_steps.append({
                "agent": self.understanding_agent.name,
                "stage": "page_ocr",
                "status": result.error_code or ("EXECUTED" if text.strip() else "NO_OUTPUT"),
                "duration_ms": round((time.perf_counter() - started) * 1000, 2),
                "details": f"page={page_number}, engine={result.engine}, lines={len(lines)}",
            })

        # Step 3: Prompt-Injection Scan on Extracted & Hidden PDF Text
        check_deadline()
        t0 = time.perf_counter()
        security = self.security_agent.scan_text_for_injection(
            security,
            "\n\n".join(page.get("text", "") for page in extraction_pages) if page_ocr else understanding["full_text"],
            understanding["all_hidden_snippets"],
        )
        if security.quarantined:
            quarantine_path = self.security_agent.quarantine_file(file_path, document_id)
        stopped = security.status in (SecurityStatus.BLOCKED, SecurityStatus.QUARANTINED)
        audit_steps.append(
            {
                "agent": self.security_agent.name,
                "stage": "prompt_injection_scan",
                "status": security.status.value,
                "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
                "details": (
                    f"detected={security.prompt_injection_detected}, "
                    f"findings={len(security.prompt_injection_findings)}, "
                    f"processing_stopped={stopped}, "
                    f"reason={'security_status_' + security.status.value.lower() if stopped else 'none'}"
                ),
            }
        )

        # Prompt-injection findings are only available after document parsing. Once
        # that scan quarantines the document, do not pass its contents to any model.
        if stopped:
            return {
                "document_id": document_id,
                "status": security.status.value,
                "security": security,
                "quarantine_path": str(quarantine_path) if quarantine_path else None,
                "understanding": understanding,
                "model_name": self.patram_client.adapter.model_name,
                "execution_mode": self.patram_client.adapter.execution_mode.value,
                "is_mock_model": self.patram_client.adapter.is_mock,
                "raw_model_response": "Blocked by SecurityAgent before model inference.",
                "fields": [],
                "audit_steps": audit_steps,
                "total_latency_ms": round((time.perf_counter() - t_start) * 1000, 2),
            }

        # Step 4: Extraction (Patram 1.5 adapter or labelled test-only fallback)
        check_deadline()
        t0 = time.perf_counter()
        image_paths = [Path(p["preprocessed_path"]) for p in understanding["pages"]]
        extraction = self.extraction_agent.extract(
            image_paths=image_paths,
            page_texts=extraction_pages if self.patram_client.adapter.is_mock else understanding["pages"],
            task=task,
            question=question,
            requested_fields=requested_fields,
            quality_scores=understanding["quality_scores"],
        )
        raw_fields = extraction["fields"]
        audit_steps.append(
            {
                "agent": self.extraction_agent.name,
                "stage": "information_extraction",
                "status": "OK",
                "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
                "details": f"model={extraction['model_name']}, is_mock={extraction['is_mock']}, fields={len(raw_fields)}",
            }
        )

        # Step 5: Independent Verification & Crop Re-reading
        check_deadline()
        t0 = time.perf_counter()
        verifications = self.verification_agent.verify_fields(
            document_id=document_id,
            document_path=file_path,
            fields=raw_fields,
            pages=understanding["pages"],
            primary_is_mock=bool(extraction["is_mock"]),
            page_ocr=page_ocr,
        )
        audit_steps.append(
            {
                "agent": self.verification_agent.name,
                "stage": "independent_and_crop_verification",
                "status": "OK",
                "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
                "details": f"verified_fields={len(verifications)}",
            }
        )

        # Step 6: Risk Assessment
        check_deadline()
        t0 = time.perf_counter()
        risks = self.risk_agent.score_fields(
            fields=raw_fields,
            verifications=verifications,
            quality_scores=understanding["quality_scores"],
            prompt_injection_detected=security.prompt_injection_detected,
        )
        audit_steps.append(
            {
                "agent": self.risk_agent.name,
                "stage": "risk_scoring",
                "status": "OK",
                "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
                "details": f"scored={len(risks)}, accept_max={self.thresholds.accept_risk_max}",
            }
        )

        # Step 7: Decision Engine
        check_deadline()
        t0 = time.perf_counter()
        exec_mode = extraction.get("execution_mode", self.patram_client.adapter.execution_mode.value)
        verified_results = self.decision_agent.decide_fields(
            fields=raw_fields,
            verifications=verifications,
            risks=risks,
            model_name=extraction["model_name"],
            is_mock_model=bool(extraction["is_mock"]),
            execution_mode=exec_mode,
            document_quarantined=security.quarantined,
            prompt_injection_detected=security.prompt_injection_detected,
        )
        counts = {
            "ACCEPT": sum(1 for r in verified_results if r.decision.value == "ACCEPT"),
            "SEND_FOR_REVIEW": sum(1 for r in verified_results if r.decision.value == "SEND_FOR_REVIEW"),
            "ABSTAIN": sum(1 for r in verified_results if r.decision.value == "ABSTAIN"),
            "QUARANTINED": sum(1 for r in verified_results if r.decision.value == "QUARANTINED"),
        }
        audit_steps.append(
            {
                "agent": self.decision_agent.name,
                "stage": "decision_policy",
                "status": "OK",
                "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
                "details": str(counts),
            }
        )

        return {
            "document_id": document_id,
            "status": "QUARANTINED" if security.quarantined else "COMPLETED",
            "security": security,
            "quarantine_path": str(quarantine_path) if quarantine_path else None,
            "understanding": understanding,
            "model_name": extraction["model_name"],
            "execution_mode": exec_mode,
            "is_mock_model": bool(extraction["is_mock"]),
            "raw_model_response": extraction.get("raw_response", ""),
            "fields": verified_results,
            "decision_counts": counts,
            "audit_steps": audit_steps,
            "total_latency_ms": round((time.perf_counter() - t_start) * 1000, 2),
        }
