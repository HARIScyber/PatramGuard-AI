"""Security Agent: validates files, scans with ClamAV/YARA, detects prompt injection, enforces quarantine."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import List, Optional

from backend.config import Settings
from backend.processing.ingestion import ValidationResult
from backend.schemas.models import SecurityScanResult, SecurityStatus
from backend.security.malware_scanner import scan_file_with_clamav
from backend.security.prompt_protection import detect_prompt_injection
from backend.security.yara_scanner import scan_file_with_yara


class SecurityAgent:
    name = "SecurityAgent"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def scan_file(self, file_path: Path, validation: ValidationResult) -> SecurityScanResult:
        alerts: List[str] = []
        status = SecurityStatus.CLEAN
        quarantined = False

        if not validation.valid:
            status = SecurityStatus.BLOCKED
            alerts.extend(validation.issues)

        clam = scan_file_with_clamav(file_path, self.settings)
        if clam.status == "infected":
            status = SecurityStatus.QUARANTINED
            quarantined = True
            alerts.append(f"ClamAV detected malware: {clam.signature}")
        elif self.settings.require_clamav and clam.status != "clean":
            status = SecurityStatus.BLOCKED
            alerts.append("A required malware scan did not complete. Processing blocked.")

        yara_status, yara_matches = scan_file_with_yara(file_path, self.settings)
        for m in yara_matches:
            sev = m.get("severity", "medium")
            alerts.append(f"YARA [{sev}] {m.get('rule')}: {m.get('description')}")
            if sev == "critical":
                status = SecurityStatus.QUARANTINED
                quarantined = True
            elif sev == "high" and status == SecurityStatus.CLEAN:
                status = SecurityStatus.WARNING

        if validation.pdf_flags:
            high_flags = {"PDF_JAVASCRIPT", "PDF_JS_SHORT", "PDF_JS_INLINE", "PDF_JS_HEX", "PDF_LAUNCH_ACTION", "PDF_EMBEDDED_FILE"}
            for fl in validation.pdf_flags:
                alerts.append(f"PDF structural flag: {fl}")
            if any(f in high_flags for f in validation.pdf_flags):
                if self.settings.quarantine_on_high_risk:
                    status = SecurityStatus.QUARANTINED
                    quarantined = True
                elif status == SecurityStatus.CLEAN:
                    status = SecurityStatus.WARNING
            elif status == SecurityStatus.CLEAN:
                status = SecurityStatus.WARNING

        return SecurityScanResult(
            status=status,
            quarantined=quarantined,
            file_validation_passed=validation.valid,
            file_validation_issues=validation.issues,
            clamav_status=clam.status,
            clamav_details=clam.details,
            yara_status=yara_status,
            yara_matches=yara_matches,
            pdf_active_content_flags=validation.pdf_flags,
            alerts=alerts,
        )

    def scan_text_for_injection(
        self,
        scan: SecurityScanResult,
        full_text: str,
        hidden_snippets: Optional[List[str]] = None,
    ) -> SecurityScanResult:
        res = detect_prompt_injection(full_text, hidden_snippets)
        if res["detected"]:
            scan.prompt_injection_detected = True
            scan.prompt_injection_findings = res["findings"]
            for f in res["findings"]:
                scan.alerts.append(
                    f"Prompt injection [{f['severity']}] {f['rule_id']}: {f['description']}"
                )
            if res["quarantine_recommended"] and self.settings.quarantine_on_high_risk:
                scan.status = SecurityStatus.QUARANTINED
                scan.quarantined = True
            elif scan.status == SecurityStatus.CLEAN:
                scan.status = SecurityStatus.WARNING
        return scan

    def quarantine_file(self, file_path: Path, document_id: str) -> Optional[Path]:
        if not file_path.exists():
            return None
        q_dir = self.settings.storage_path / "quarantine"
        q_dir.mkdir(parents=True, exist_ok=True)
        dest = q_dir / f"{document_id}_{file_path.name}.quarantined"
        shutil.copy2(str(file_path), str(dest))
        return dest
