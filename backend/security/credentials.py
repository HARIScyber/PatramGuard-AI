"""Opaque credential lifecycle helpers.

Only SHA-256 hashes of high-entropy random tokens are persisted. The plaintext
token is returned once at issuance/rotation and is never logged or stored.
"""

from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import datetime, timedelta
from typing import Optional, Tuple

from sqlalchemy.orm import Session

from backend.database.models import AuthenticationEventRecord, CredentialRecord, UserAccountRecord

ALLOWED_ROLES = {"user", "reviewer", "administrator"}
ACTIVE_STATUS = "active"


def hash_credential(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_credential_token() -> str:
    return f"pg_{secrets.token_urlsafe(40)}"


def record_authentication_event(
    db: Optional[Session],
    *,
    action: str,
    success: bool,
    reason: str = "",
    user_id: Optional[str] = None,
    credential_id: Optional[str] = None,
) -> None:
    if db is None or not isinstance(db, Session):
        return
    db.add(
        AuthenticationEventRecord(
            user_id=user_id,
            credential_id=credential_id,
            action=action,
            success=success,
            reason=reason[:500],
        )
    )
    db.commit()


def ensure_user(db: Session, user_id: str, role: str, display_name: Optional[str] = None) -> UserAccountRecord:
    if role not in ALLOWED_ROLES:
        raise ValueError(f"Unsupported credential role: {role}")
    user = db.query(UserAccountRecord).filter(UserAccountRecord.user_id == user_id).first()
    if user is None:
        user = UserAccountRecord(user_id=user_id, role=role, status=ACTIVE_STATUS, display_name=display_name)
        db.add(user)
    else:
        user.role = role
        if display_name:
            user.display_name = display_name
    db.commit()
    db.refresh(user)
    return user


def issue_credential(
    db: Session,
    *,
    user_id: str,
    role: str,
    expires_in_seconds: Optional[int],
    label: Optional[str] = None,
    display_name: Optional[str] = None,
) -> Tuple[CredentialRecord, str]:
    user = ensure_user(db, user_id, role, display_name)
    raw_token = generate_credential_token()
    expires_at = None
    if expires_in_seconds is not None:
        expires_at = datetime.utcnow() + timedelta(seconds=expires_in_seconds)
    record = CredentialRecord(
        credential_id=f"cred_{uuid.uuid4().hex[:16]}",
        user_id=user.user_id,
        role=role,
        token_hash=hash_credential(raw_token),
        token_prefix=raw_token[:12],
        label=label,
        expires_at=expires_at,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    record_authentication_event(
        db,
        action="credential_issued",
        success=True,
        user_id=user.user_id,
        credential_id=record.credential_id,
    )
    return record, raw_token


def credential_is_active(record: CredentialRecord, user: UserAccountRecord, now: Optional[datetime] = None) -> bool:
    current = now or datetime.utcnow()
    return (
        user.status == ACTIVE_STATUS
        and record.revoked_at is None
        and (record.expires_at is None or record.expires_at > current)
    )


def authenticate_credential(
    db: Session,
    raw_token: str,
    expected_role: str,
) -> Optional[Tuple[CredentialRecord, UserAccountRecord]]:
    record = db.query(CredentialRecord).filter(CredentialRecord.token_hash == hash_credential(raw_token)).first()
    if record is None or record.role != expected_role:
        return None
    user = db.query(UserAccountRecord).filter(UserAccountRecord.user_id == record.user_id).first()
    if user is None or not credential_is_active(record, user):
        return None
    record.last_used_at = datetime.utcnow()
    db.commit()
    return record, user


def revoke_credential(db: Session, record: CredentialRecord) -> None:
    record.revoked_at = datetime.utcnow()
    db.commit()
    record_authentication_event(
        db,
        action="credential_revoked",
        success=True,
        user_id=record.user_id,
        credential_id=record.credential_id,
    )


def rotate_credential(db: Session, record: CredentialRecord) -> Tuple[CredentialRecord, str]:
    remaining_seconds = None
    if record.expires_at:
        remaining_seconds = max(60, int((record.expires_at - datetime.utcnow()).total_seconds()))
    user_id = record.user_id
    role = record.role
    label = record.label
    revoke_credential(db, record)
    return issue_credential(
        db,
        user_id=user_id,
        role=role,
        expires_in_seconds=remaining_seconds,
        label=label,
    )


def set_user_status(db: Session, user: UserAccountRecord, status: str) -> None:
    if status not in {"active", "disabled"}:
        raise ValueError("User status must be active or disabled.")
    user.status = status
    db.commit()
    record_authentication_event(
        db,
        action="user_status_changed",
        success=True,
        user_id=user.user_id,
        reason=status,
    )
