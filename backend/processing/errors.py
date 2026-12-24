"""Safe, structured errors for document processing boundaries."""

from __future__ import annotations

from typing import Any, Dict, Optional


class DocumentProcessingError(RuntimeError):
    def __init__(
        self,
        error_code: str,
        message: str,
        *,
        http_status: int = 422,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.error_code = error_code
        self.message = message
        self.http_status = http_status
        self.details = details or {}


def invalid_document(message: str = "Document could not be decoded safely.") -> DocumentProcessingError:
    return DocumentProcessingError("INVALID_DOCUMENT", message, http_status=422)
