"""Patient-controlled access & consent."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.security import generate_secure_token
from app.models import AccessToken, ConsentRecord, User
from app.services.notifications import notify


def grant_consent(db: Session, patient_id: str, *, grantee_user_id: str | None, grantee_role: str,
                  scope: list[str], record_ids: list[str], purpose: str, expires_at: datetime | None,
                  created_by: User | None, patient_user_id: str, grantee_notify_user_id: str | None) -> ConsentRecord:
    c = ConsentRecord(
        patient_id=patient_id, grantee_user_id=grantee_user_id, grantee_role=grantee_role,
        scope=scope, record_ids=record_ids, purpose=purpose, status="active",
        expires_at=expires_at, created_by=created_by.id if created_by else None,
    )
    db.add(c)
    db.flush()
    record_audit(db, "consent_granted", actor=created_by, resource_type="consent", resource_id=c.id,
                 patient_id=patient_id, metadata={"grantee_user_id": grantee_user_id, "scope": scope})
    notify(db, patient_user_id, type="consent_granted", title="Access granted",
           body=f"You granted access ({', '.join(scope)}).", link="/app/sharing", patient_id=patient_id)
    if grantee_notify_user_id:
        notify(db, grantee_notify_user_id, type="consent_received", title="You were granted access to a patient's records",
               body=purpose, link="/family", patient_id=patient_id)
    return c


def revoke_consent(db: Session, consent: ConsentRecord, *, actor: User | None, patient_user_id: str) -> None:
    consent.status = "revoked"
    consent.revoked_at = datetime.now(timezone.utc)
    db.flush()
    record_audit(db, "consent_revoked", actor=actor, resource_type="consent", resource_id=consent.id,
                 patient_id=consent.patient_id)
    notify(db, patient_user_id, type="consent_revoked", title="Access revoked",
           body="A granted access was revoked.", link="/app/sharing", patient_id=consent.patient_id)
    if consent.grantee_user_id:
        notify(db, consent.grantee_user_id, type="consent_revoked", title="Your access was revoked",
               body="The patient revoked your access.", patient_id=consent.patient_id)


def create_sharing_link(db: Session, patient_id: str, *, scope: list[str], record_ids: list[str], purpose: str,
                        ttl_hours: int, created_by: User | None, max_uses: int | None = None) -> AccessToken:
    from app.core.config import settings

    tok = AccessToken(
        patient_id=patient_id, token=generate_secure_token(32), kind="sharing_link",
        scope=scope, record_ids=record_ids, purpose=purpose,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=ttl_hours or settings.SHARING_LINK_DEFAULT_TTL_HOURS),
        created_by=created_by.id if created_by else None, max_uses=max_uses,
    )
    db.add(tok)
    db.flush()
    record_audit(db, "sharing_link_created", actor=created_by, resource_type="access_token", resource_id=tok.id, patient_id=patient_id)
    return tok

