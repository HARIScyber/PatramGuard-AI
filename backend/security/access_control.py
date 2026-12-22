"""Path traversal protection, quarantine isolation, and optional API-key enforcement."""

from __future__ import annotations

import secrets
from pathlib import Path
from typing import Optional

from fastapi import Header, HTTPException, status

from backend.config import Settings, get_settings


def resolve_safe_storage_path(base_dir: Path, relative_name: str) -> Path:
    """Ensure resolved file path stays strictly inside base_dir."""
    base = base_dir.resolve()
    candidate = (base / Path(relative_name).name).resolve()
    if base not in candidate.parents and candidate != base:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file path.",
        )
    return candidate


def verify_api_key(
    x_api_key: Optional[str] = Header(default=None),
) -> None:
    """Enforce API_KEY only when configured in environment."""
    settings: Settings = get_settings()
    if not settings.api_key:
        return
    if not x_api_key or not secrets.compare_digest(x_api_key, settings.api_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key.",
        )


def verify_reviewer_key(
    x_reviewer_key: Optional[str] = Header(default=None),
) -> None:
    """Enforce REVIEWER_API_KEY only when configured in environment."""
    settings: Settings = get_settings()
    if not settings.reviewer_api_key:
        return
    if not x_reviewer_key or not secrets.compare_digest(x_reviewer_key, settings.reviewer_api_key):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Reviewer authorization required.",
        )
