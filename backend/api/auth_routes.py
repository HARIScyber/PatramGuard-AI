"""Administrator-managed credential lifecycle endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.database.models import CredentialRecord, UserAccountRecord, get_db
from backend.schemas.models import CredentialIssueRequest, UserStatusRequest
from backend.security.access_control import Principal, get_admin_principal
from backend.security.credentials import issue_credential, rotate_credential, revoke_credential, set_user_status

router = APIRouter(prefix="/api/v1/admin", tags=["authentication"])


def _serialize_credential(record: CredentialRecord) -> dict:
    return {
        "credential_id": record.credential_id,
        "user_id": record.user_id,
        "role": record.role,
        "token_prefix": record.token_prefix,
        "label": record.label,
        "expires_at": record.expires_at.isoformat() + "Z" if record.expires_at else None,
        "revoked_at": record.revoked_at.isoformat() + "Z" if record.revoked_at else None,
        "last_used_at": record.last_used_at.isoformat() + "Z" if record.last_used_at else None,
        "created_at": record.created_at.isoformat() + "Z" if record.created_at else None,
    }


@router.post("/credentials", dependencies=[Depends(get_admin_principal)])
def create_credential(
    payload: CredentialIssueRequest,
    db: Session = Depends(get_db),
    administrator: Principal = Depends(get_admin_principal),
):
    record, raw_token = issue_credential(
        db,
        user_id=payload.subject_id,
        role=payload.role,
        expires_in_seconds=payload.expires_in_seconds,
        label=payload.label,
        display_name=payload.display_name,
    )
    return {
        "credential": _serialize_credential(record),
        "token": raw_token,
        "warning": "Store this token securely; it will not be returned again.",
    }


@router.get("/credentials", dependencies=[Depends(get_admin_principal)])
def list_credentials(
    db: Session = Depends(get_db),
    administrator: Principal = Depends(get_admin_principal),
):
    rows = db.query(CredentialRecord).order_by(CredentialRecord.created_at.desc()).all()
    return {"credentials": [_serialize_credential(row) for row in rows]}


@router.post("/credentials/{credential_id}/revoke", dependencies=[Depends(get_admin_principal)])
def revoke_credential_route(
    credential_id: str,
    db: Session = Depends(get_db),
    administrator: Principal = Depends(get_admin_principal),
):
    record = db.query(CredentialRecord).filter(CredentialRecord.credential_id == credential_id).first()
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Credential not found.")
    revoke_credential(db, record)
    return {"revoked": True, "credential": _serialize_credential(record)}


@router.post("/credentials/{credential_id}/rotate", dependencies=[Depends(get_admin_principal)])
def rotate_credential_route(
    credential_id: str,
    db: Session = Depends(get_db),
    administrator: Principal = Depends(get_admin_principal),
):
    old_record = db.query(CredentialRecord).filter(CredentialRecord.credential_id == credential_id).first()
    if old_record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Credential not found.")
    new_record, raw_token = rotate_credential(db, old_record)
    return {
        "credential": _serialize_credential(new_record),
        "token": raw_token,
        "warning": "Store this token securely; it will not be returned again.",
    }


@router.patch("/users/{user_id}/status", dependencies=[Depends(get_admin_principal)])
def update_user_status(
    user_id: str,
    payload: UserStatusRequest,
    db: Session = Depends(get_db),
    administrator: Principal = Depends(get_admin_principal),
):
    user = db.query(UserAccountRecord).filter(UserAccountRecord.user_id == user_id).first()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    set_user_status(db, user, payload.status)
    return {"user_id": user.user_id, "role": user.role, "status": user.status}
