"""Credential-backed authentication, role authorization and safe path handling."""

from __future__ import annotations

import hashlib
import logging
import secrets
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from backend.config import Settings, get_settings
from backend.database.models import CredentialRecord, UserAccountRecord, get_db
from backend.security.credentials import authenticate_credential, record_authentication_event
from backend.security.resource_controls import enforce_rate_limit

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Principal:
    subject: str
    role: str
    auth_type: str
    credential_id: Optional[str] = None


def _is_session(db: object) -> bool:
    return isinstance(db, Session)


def _auth_failure(
    message: str,
    code: int,
    settings: Settings,
    credential: Optional[str] = None,
    db: Optional[Session] = None,
) -> None:
    logger.warning("authorization_failure reason=%s", message)
    record_authentication_event(db, action="authentication_failure", success=False, reason=message)
    key = hashlib.sha256((credential or "missing").encode("utf-8", errors="ignore")).hexdigest()[:24]
    enforce_rate_limit(
        f"auth-failure:{key}",
        settings.auth_failure_limit_per_minute,
        settings.rate_limit_window_seconds,
        "Too many authentication failures.",
        settings=settings,
    )
    raise HTTPException(status_code=code, detail=message)


def _legacy_principal(raw_token: Optional[str], expected_role: str, settings: Settings) -> Optional[Principal]:
    candidates = {
        "user": [(settings.api_key, settings.api_user_id, "legacy_api_key")],
        "reviewer": [(settings.reviewer_api_key, settings.reviewer_user_id, "legacy_reviewer_key")],
        "administrator": [
            (settings.admin_api_key, settings.admin_user_id, "legacy_admin_key"),
            (settings.auth_bootstrap_admin_key, settings.admin_user_id, "bootstrap_admin_key"),
        ],
    }
    for configured, subject, auth_type in candidates[expected_role]:
        if configured and raw_token and secrets.compare_digest(raw_token, configured):
            return Principal(subject=subject, role=expected_role, auth_type=auth_type)
    return None


def _has_active_database_credentials(db: Session, expected_role: str) -> bool:
    return (
        db.query(CredentialRecord)
        .join(UserAccountRecord)
        .filter(
            CredentialRecord.role == expected_role,
            CredentialRecord.revoked_at.is_(None),
            UserAccountRecord.status == "active",
        )
        .first()
        is not None
    )


def _authenticate(
    raw_token: Optional[str],
    expected_role: str,
    settings: Settings,
    db: Optional[Session] = None,
) -> Principal:
    session = db if _is_session(db) else None

    if raw_token and session is not None:
        credential = authenticate_credential(session, raw_token, expected_role)
        if credential is not None:
            record, user = credential
            record_authentication_event(
                session,
                action="authentication_success",
                success=True,
                user_id=user.user_id,
                credential_id=record.credential_id,
            )
            return Principal(
                subject=user.user_id,
                role=user.role,
                auth_type="opaque_credential",
                credential_id=record.credential_id,
            )

    legacy = _legacy_principal(raw_token, expected_role, settings)
    if legacy is not None:
        record_authentication_event(
            session,
            action="authentication_success",
            success=True,
            user_id=legacy.subject,
        )
        return legacy

    configured_legacy = (
        settings.api_key
        if expected_role == "user"
        else settings.reviewer_api_key
        if expected_role == "reviewer"
        else settings.admin_api_key or settings.auth_bootstrap_admin_key
    )
    if (
        not raw_token
        and settings.app_env.lower() != "production"
        and (session is None or not _has_active_database_credentials(session, expected_role))
        and not configured_legacy
    ):
        return Principal(subject=f"development-{expected_role}", role=expected_role, auth_type="development")

    if (
        settings.app_env.lower() == "production"
        and not configured_legacy
        and (session is None or not _has_active_database_credentials(session, expected_role))
    ):
        _auth_failure(
            f"{expected_role.title()} authentication is not configured.",
            status.HTTP_503_SERVICE_UNAVAILABLE,
            settings,
            raw_token,
            session,
        )

    code = status.HTTP_403_FORBIDDEN if expected_role != "user" else status.HTTP_401_UNAUTHORIZED
    message = {
        "user": "Invalid or missing API credential.",
        "reviewer": "Reviewer authorization required.",
        "administrator": "Administrator authorization required.",
    }[expected_role]
    _auth_failure(message, code, settings, raw_token, session)
    raise AssertionError("unreachable")


def get_current_principal(
    x_api_key: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> Principal:
    return _authenticate(x_api_key, "user", get_settings(), db)


def get_reviewer_principal(
    x_reviewer_key: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> Principal:
    return _authenticate(x_reviewer_key, "reviewer", get_settings(), db)


def get_admin_principal(
    x_admin_key: Optional[str] = Header(default=None, alias="X-Admin-Key"),
    db: Session = Depends(get_db),
) -> Principal:
    return _authenticate(x_admin_key, "administrator", get_settings(), db)


def authorize_document_access(document, principal: Principal) -> None:
    """Prevent cross-user access while allowing administrators to investigate documents."""
    owner_id = getattr(document, "owner_id", None)
    if principal.role == "administrator":
        return
    if owner_id is None or owner_id != principal.subject:
        _auth_failure("Document access denied.", status.HTTP_404_NOT_FOUND, get_settings())


def resolve_safe_storage_path(base_dir: Path, relative_name: str) -> Path:
    """Ensure resolved file path stays strictly inside base_dir."""
    base = base_dir.resolve()
    candidate = (base / Path(relative_name).name).resolve()
    if base not in candidate.parents and candidate != base:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid file path.")
    return candidate


def verify_api_key(
    x_api_key: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> None:
    _authenticate(x_api_key, "user", get_settings(), db)


def verify_reviewer_key(
    x_reviewer_key: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> None:
    _authenticate(x_reviewer_key, "reviewer", get_settings(), db)


def verify_admin_key(
    x_admin_key: Optional[str] = Header(default=None, alias="X-Admin-Key"),
    db: Session = Depends(get_db),
) -> None:
    _authenticate(x_admin_key, "administrator", get_settings(), db)
