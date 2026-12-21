"""SQLAlchemy models for LIFEKEY.

Complete relational schema. Medical facts are NOT stored as one unstructured
JSON blob; every important fact is a typed row with provenance. JSON columns are
used only for small flexible attribute sets (e.g. permission scope lists).
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


def _uuid() -> str:
    return uuid.uuid4().hex


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ----------------------------- Roles & users -----------------------------

ROLE_PATIENT = "patient"
ROLE_DOCTOR = "doctor"
ROLE_FAMILY = "family_member"
ROLE_CAREGIVER = "caregiver"
ROLE_EMERGENCY = "emergency_medical"
ROLE_ADMIN = "administrator"

ALL_ROLES = [ROLE_PATIENT, ROLE_DOCTOR, ROLE_FAMILY, ROLE_CAREGIVER, ROLE_EMERGENCY, ROLE_ADMIN]


class Role(Base):
    __tablename__ = "roles"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default=ROLE_PATIENT, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    preferred_language: Mapped[str] = mapped_column(String(16), default="en")
    timezone: Mapped[str] = mapped_column(String(64), default="UTC")
    terms_accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    terms_version: Mapped[str] = mapped_column(String(16), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)

    patient_profile: Mapped["PatientProfile | None"] = relationship(back_populates="user", uselist=False)
    doctor_profile: Mapped["DoctorProfile | None"] = relationship(back_populates="user", uselist=False)


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    replaced_by_id: Mapped[str | None] = mapped_column(String(32))
    ip_address: Mapped[str] = mapped_column(String(64), default="")
    user_agent: Mapped[str] = mapped_column(String(255), default="")


class PatientProfile(Base):
    __tablename__ = "patient_profiles"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), unique=True, nullable=False)
    patient_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    first_name: Mapped[str] = mapped_column(String(128), default="")
    last_name: Mapped[str] = mapped_column(String(128), default="")
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    gender: Mapped[str] = mapped_column(String(32), default="")
    blood_group: Mapped[str] = mapped_column(String(8), default="")
    blood_group_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    phone: Mapped[str] = mapped_column(String(32), default="")
    email: Mapped[str] = mapped_column(String(255), default="")
    address: Mapped[str] = mapped_column(String(512), default="")
    city: Mapped[str] = mapped_column(String(128), default="")
    country: Mapped[str] = mapped_column(String(128), default="")
    emergency_contact_name: Mapped[str] = mapped_column(String(255), default="")
    emergency_contact_phone: Mapped[str] = mapped_column(String(32), default="")
    emergency_contact_relation: Mapped[str] = mapped_column(String(64), default="")
    preferred_language: Mapped[str] = mapped_column(String(16), default="en")
    preferences: Mapped[dict] = mapped_column(JSON, default=dict)
    # Optional emergency PIN for responders who do not have a LIFEKEY account.
    # Stored only as a bcrypt hash. Empty hash = PIN (break-glass) access disabled.
    emergency_pin_hash: Mapped[str] = mapped_column(String(255), default="")
    emergency_pin_set_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    emergency_pin_failures: Mapped[int] = mapped_column(Integer, default=0)
    emergency_pin_locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)

    user: Mapped[User] = relationship(back_populates="patient_profile")
    identity: Mapped["MedicalIdentity | None"] = relationship(back_populates="patient", uselist=False, cascade="all, delete-orphan")


class DoctorProfile(Base):
    __tablename__ = "doctor_profiles"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), unique=True, nullable=False)
    license_number: Mapped[str] = mapped_column(String(128), default="")
    specialization: Mapped[str] = mapped_column(String(128), default="")
    hospital: Mapped[str] = mapped_column(String(255), default="")
    department: Mapped[str] = mapped_column(String(128), default="")
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)

    user: Mapped[User] = relationship(back_populates="doctor_profile")


class Location(Base):
    """Where care/testing happened. Patient can see which hospital/clinic/lab."""
    __tablename__ = "locations"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    type: Mapped[str] = mapped_column(String(32), default="hospital")  # hospital|clinic|lab|imaging|telehealth|pharmacy|other
    address: Mapped[str] = mapped_column(String(512), default="")
    city: Mapped[str] = mapped_column(String(128), default="")
    country: Mapped[str] = mapped_column(String(128), default="")
    phone: Mapped[str] = mapped_column(String(32), default="")
    geo_lat: Mapped[float | None] = mapped_column(Float)
    geo_lon: Mapped[float | None] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)


class MedicalIdentity(Base):
    __tablename__ = "medical_identities"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id"), unique=True, nullable=False)
    identity_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)

    patient: Mapped[PatientProfile] = relationship(back_populates="identity")
    qr_identities: Mapped[list["QRIdentity"]] = relationship(back_populates="identity", cascade="all, delete-orphan")


class QRIdentity(Base):
    __tablename__ = "qr_identities"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    identity_id: Mapped[str] = mapped_column(ForeignKey("medical_identities.id"), nullable=False)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id"), nullable=False, index=True)
    token: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String(32), default="emergency")  # emergency | identity
    status: Mapped[str] = mapped_column(String(16), default="active")  # active | revoked
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    regenerated_from_id: Mapped[str | None] = mapped_column(String(32))

    identity: Mapped[MedicalIdentity] = relationship(back_populates="qr_identities")


# ----------------------------- Consent & permissions -----------------------------

class ConsentRecord(Base):
    __tablename__ = "consent_records"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id"), nullable=False, index=True)
    grantee_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    grantee_role: Mapped[str] = mapped_column(String(32), default="")
    scope: Mapped[list] = mapped_column(JSON, default=list)  # e.g. ["timeline","documents","medications",...] or ["*"]
    record_ids: Mapped[list] = mapped_column(JSON, default=list)  # record-specific permissions; empty => all in scope
    purpose: Mapped[str] = mapped_column(String(255), default="")
    status: Mapped[str] = mapped_column(String(16), default="active")  # active | revoked | expired
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)

    permissions: Mapped[list["Permission"]] = relationship(back_populates="consent", cascade="all, delete-orphan")


class Permission(Base):
    __tablename__ = "permissions"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    consent_id: Mapped[str] = mapped_column(ForeignKey("consent_records.id"), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(32))
    permission: Mapped[str] = mapped_column(String(32), default="view")  # view | add | edit | manage

    consent: Mapped[ConsentRecord] = relationship(back_populates="permissions")


class AccessToken(Base):
    __tablename__ = "access_tokens"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id"), nullable=False, index=True)
    token: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String(32), default="sharing_link")
    scope: Mapped[list] = mapped_column(JSON, default=list)
    record_ids: Mapped[list] = mapped_column(JSON, default=list)
    purpose: Mapped[str] = mapped_column(String(255), default="")
    created_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    use_count: Mapped[int] = mapped_column(Integer, default=0)
    max_uses: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)


class FamilyRelationship(Base):
    __tablename__ = "family_relationships"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id"), nullable=False, index=True)
    member_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    invited_email: Mapped[str] = mapped_column(String(255), default="")
    relationship_type: Mapped[str] = mapped_column(String(64), default="")
    status: Mapped[str] = mapped_column(String(16), default="invited")  # invited | active | revoked
    consent_id: Mapped[str | None] = mapped_column(ForeignKey("consent_records.id"))
    invited_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CaregiverRelationship(Base):
    __tablename__ = "caregiver_relationships"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id"), nullable=False, index=True)
    member_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    invited_email: Mapped[str] = mapped_column(String(255), default="")
    relationship_type: Mapped[str] = mapped_column(String(64), default="caregiver")
    status: Mapped[str] = mapped_column(String(16), default="invited")
    consent_id: Mapped[str | None] = mapped_column(ForeignKey("consent_records.id"))
    invited_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class EmergencyAccessSession(Base):
    __tablename__ = "emergency_access_sessions"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id"), nullable=False, index=True)
    qr_identity_id: Mapped[str | None] = mapped_column(ForeignKey("qr_identities.id"))
    professional_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    professional_name: Mapped[str] = mapped_column(String(255), default="")
    token: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    reason: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(16), default="active")  # active | expired | revoked
    scope: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notified_patient: Mapped[bool] = mapped_column(Boolean, default=False)
    # account = signed-in emergency professional; emergency_pin = no-account break-glass with patient PIN
    access_method: Mapped[str] = mapped_column(String(32), default="account")


# ----------------------------- Medical documents -----------------------------

DOC_TYPES = [
    "prescription", "lab_report", "discharge_summary", "consultation_note",
    "medical_certificate", "diagnostic_report", "imaging_report", "vaccination_record",
    "hospital_admission", "unknown", "other",
]

class MedicalDocument(Base):
    __tablename__ = "medical_documents"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id"), nullable=False, index=True)
    uploaded_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    title: Mapped[str] = mapped_column(String(512), default="")
    doc_type: Mapped[str] = mapped_column(String(32), default="unknown")
    original_filename: Mapped[str] = mapped_column(String(512), default="")
    stored_path: Mapped[str] = mapped_column(String(1024), default="")
    mime_type: Mapped[str] = mapped_column(String(128), default="")
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    sha256: Mapped[str] = mapped_column(String(64), default="", index=True)
    source: Mapped[str] = mapped_column(String(64), default="uploaded")  # uploaded|email|abdm|lab|hospital_portal|doctor|patient
    source_label: Mapped[str] = mapped_column(String(255), default="")
    document_date: Mapped[date | None] = mapped_column(Date)
    page_count: Mapped[int] = mapped_column(Integer, default=1)
    ocr_status: Mapped[str] = mapped_column(String(32), default="pending")  # pending|processing|done|failed|needs_review
    ocr_engine: Mapped[str] = mapped_column(String(32), default="")
    ocr_text: Mapped[str] = mapped_column(Text, default="")
    ocr_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    classification_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    extraction_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    processing_status: Mapped[str] = mapped_column(String(32), default="pending")  # pending|processing|done|failed
    verification_status: Mapped[str] = mapped_column(String(32), default="requires_review")  # requires_review|verified|rejected
    is_duplicate: Mapped[bool] = mapped_column(Boolean, default=False)
    duplicate_of_id: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)

    facts: Mapped[list["ExtractedFact"]] = relationship(back_populates="document", cascade="all, delete-orphan")


class ExtractedFact(Base):
    __tablename__ = "extracted_facts"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id"), nullable=False, index=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("medical_documents.id"), nullable=False, index=True)
    fact_type: Mapped[str] = mapped_column(String(64), nullable=False)  # medication|condition|allergy|lab|date|doctor|hospital|dosage|...
    field_name: Mapped[str] = mapped_column(String(128), default="")
    value: Mapped[dict] = mapped_column(JSON, default=dict)
    raw_value: Mapped[str] = mapped_column(Text, default="")
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    verification_status: Mapped[str] = mapped_column(String(32), default="requires_review")  # requires_review|verified|corrected|rejected
    evidence_location: Mapped[str] = mapped_column(String(255), default="")  # e.g. "page 1, line 3"
    page: Mapped[int | None] = mapped_column(Integer)
    original_text: Mapped[str] = mapped_column(Text, default="")
    verified_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    correction: Mapped[dict | None] = mapped_column(JSON)
    provenance_id: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)

    document: Mapped[MedicalDocument] = relationship(back_populates="facts")


# ----------------------------- Longitudinal memory -----------------------------

EVENT_TYPES = [
    "consultation", "symptom", "medication", "prescription", "diagnosis", "surgery",
    "hospitalization", "lab_test", "diagnostic_test", "allergy", "immunization",
    "procedure", "follow_up", "appointment", "patient_reported", "doctor_verified", "other",
]

class MedicalEvent(Base):
    __tablename__ = "medical_events"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id"), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    event_date: Mapped[date | None] = mapped_column(Date, index=True)
    end_date: Mapped[date | None] = mapped_column(Date)
    provider: Mapped[str] = mapped_column(String(255), default="")
    hospital: Mapped[str] = mapped_column(String(255), default="")
    verification_status: Mapped[str] = mapped_column(String(32), default="patient_reported")
    source_type: Mapped[str] = mapped_column(String(32), default="patient_reported")
    source_document_id: Mapped[str | None] = mapped_column(ForeignKey("medical_documents.id"))
    created_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    location_id: Mapped[str | None] = mapped_column(ForeignKey("locations.id"))
    provenance_id: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)


class MedicalCondition(Base):
    __tablename__ = "medical_conditions"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="documented")  # documented|active|resolved|...
    onset_date: Mapped[date | None] = mapped_column(Date)
    resolved_date: Mapped[date | None] = mapped_column(Date)
    verification_status: Mapped[str] = mapped_column(String(32), default="patient_reported")
    source_document_id: Mapped[str | None] = mapped_column(ForeignKey("medical_documents.id"))
    provenance_id: Mapped[str | None] = mapped_column(String(32))
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)


class Allergy(Base):
    __tablename__ = "allergies"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id"), nullable=False, index=True)
    allergen: Mapped[str] = mapped_column(String(255), nullable=False)
    reaction: Mapped[str] = mapped_column(String(255), default="")
    severity: Mapped[str] = mapped_column(String(32), default="unknown")
    verification_status: Mapped[str] = mapped_column(String(32), default="patient_reported")
    source_document_id: Mapped[str | None] = mapped_column(ForeignKey("medical_documents.id"))
    provenance_id: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)


class Medication(Base):
    __tablename__ = "medications"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    generic_name: Mapped[str] = mapped_column(String(255), default="")
    dosage: Mapped[str] = mapped_column(String(128), default="")
    frequency: Mapped[str] = mapped_column(String(128), default="")
    route: Mapped[str] = mapped_column(String(64), default="")
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(32), default="unknown")  # active|discontinued|unknown|completed
    verification_status: Mapped[str] = mapped_column(String(32), default="patient_reported")
    source_document_id: Mapped[str | None] = mapped_column(ForeignKey("medical_documents.id"))
    provenance_id: Mapped[str | None] = mapped_column(String(32))
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)


class Prescription(Base):
    __tablename__ = "prescriptions"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id"), nullable=False, index=True)
    medication_id: Mapped[str | None] = mapped_column(ForeignKey("medications.id"))
    doctor_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    doctor_name: Mapped[str] = mapped_column(String(255), default="")
    hospital: Mapped[str] = mapped_column(String(255), default="")
    prescribed_date: Mapped[date | None] = mapped_column(Date)
    medication_name: Mapped[str] = mapped_column(String(255), default="")
    dosage: Mapped[str] = mapped_column(String(128), default="")
    frequency: Mapped[str] = mapped_column(String(128), default="")
    duration: Mapped[str] = mapped_column(String(128), default="")
    instructions: Mapped[str] = mapped_column(Text, default="")
    verification_status: Mapped[str] = mapped_column(String(32), default="patient_reported")
    source_document_id: Mapped[str | None] = mapped_column(ForeignKey("medical_documents.id"))
    provenance_id: Mapped[str | None] = mapped_column(String(32))
    created_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)


class LaboratoryTest(Base):
    __tablename__ = "laboratory_tests"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(128), default="")
    source_document_id: Mapped[str | None] = mapped_column(ForeignKey("medical_documents.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)


class LaboratoryResult(Base):
    __tablename__ = "laboratory_results"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id"), nullable=False, index=True)
    test_id: Mapped[str | None] = mapped_column(ForeignKey("laboratory_tests.id"))
    test_name: Mapped[str] = mapped_column(String(255), nullable=False)
    value: Mapped[str] = mapped_column(String(128), default="")
    value_numeric: Mapped[float | None] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(64), default="")
    reference_range_low: Mapped[float | None] = mapped_column(Float)
    reference_range_high: Mapped[float | None] = mapped_column(Float)
    reference_range_text: Mapped[str] = mapped_column(String(128), default="")
    flag: Mapped[str] = mapped_column(String(16), default="")  # H|L|normal|abnormal|""
    result_date: Mapped[date | None] = mapped_column(Date, index=True)
    verification_status: Mapped[str] = mapped_column(String(32), default="patient_reported")
    source_document_id: Mapped[str | None] = mapped_column(ForeignKey("medical_documents.id"))
    provenance_id: Mapped[str | None] = mapped_column(String(32))
    location_id: Mapped[str | None] = mapped_column(ForeignKey("locations.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)


class Consultation(Base):
    __tablename__ = "consultations"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id"), nullable=False, index=True)
    doctor_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    doctor_name: Mapped[str] = mapped_column(String(255), default="")
    hospital: Mapped[str] = mapped_column(String(255), default="")
    consultation_date: Mapped[date | None] = mapped_column(Date, index=True)
    reason: Mapped[str] = mapped_column(Text, default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    language: Mapped[str] = mapped_column(String(16), default="en")
    status: Mapped[str] = mapped_column(String(32), default="active")  # active|ended
    verification_status: Mapped[str] = mapped_column(String(32), default="patient_reported")
    created_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    provenance_id: Mapped[str | None] = mapped_column(String(32))
    location_id: Mapped[str | None] = mapped_column(ForeignKey("locations.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)


class ConsultationTranscript(Base):
    __tablename__ = "consultation_transcripts"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    consultation_id: Mapped[str] = mapped_column(ForeignKey("consultations.id"), nullable=False, index=True)
    turn_index: Mapped[int] = mapped_column(Integer, default=0)
    speaker: Mapped[str] = mapped_column(String(32), default="unknown")  # patient|doctor|unknown
    original_language: Mapped[str] = mapped_column(String(16), default="en")
    original_text: Mapped[str] = mapped_column(Text, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)


class Translation(Base):
    __tablename__ = "translations"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    transcript_id: Mapped[str] = mapped_column(ForeignKey("consultation_transcripts.id"), nullable=False, index=True)
    target_language: Mapped[str] = mapped_column(String(16), nullable=False)
    translated_text: Mapped[str] = mapped_column(Text, default="")
    provider: Mapped[str] = mapped_column(String(32), default="local_simulation")
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    uncertain: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)


class ConsultationSummary(Base):
    __tablename__ = "consultation_summaries"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    consultation_id: Mapped[str | None] = mapped_column(ForeignKey("consultations.id"), index=True)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), default="Consultation summary")
    structured: Mapped[dict] = mapped_column(JSON, default=dict)
    # Plain-language summary for the patient (in their preferred language) and an
    # English version for clinicians / sharing. Never JSON in the patient's face.
    plain_summary: Mapped[str] = mapped_column(Text, default="")
    plain_summary_english: Mapped[str] = mapped_column(Text, default="")
    plain_summary_language: Mapped[str] = mapped_column(String(16), default="en")
    status: Mapped[str] = mapped_column(String(32), default="draft")  # draft|reviewed|confirmed
    generated_by: Mapped[str] = mapped_column(String(32), default="local_fallback")
    reviewed_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)


class MedicalEpisode(Base):
    __tablename__ = "medical_episodes"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)


class Appointment(Base):
    __tablename__ = "appointments"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    appointment_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    location: Mapped[str] = mapped_column(String(255), default="")
    provider: Mapped[str] = mapped_column(String(255), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(32), default="scheduled")
    created_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)


# ----------------------------- Knowledge graph -----------------------------

class KnowledgeGraphEdge(Base):
    __tablename__ = "knowledge_graph_edges"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id"), nullable=False, index=True)
    source_type: Mapped[str] = mapped_column(String(64), nullable=False)  # patient|doctor|consultation|symptom|condition|medication|prescription|lab_test|result|event|document|episode
    source_id: Mapped[str] = mapped_column(String(32), nullable=False)
    target_type: Mapped[str] = mapped_column(String(64), nullable=False)
    target_id: Mapped[str] = mapped_column(String(32), nullable=False)
    relationship: Mapped[str] = mapped_column(String(64), nullable=False)  # e.g. prescribed, documents, follows_up, related_to, measured_in
    evidence: Mapped[str] = mapped_column(Text, default="")
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    ai_inferred: Mapped[bool] = mapped_column(Boolean, default=False)
    verification_status: Mapped[str] = mapped_column(String(32), default="requires_review")
    source_date: Mapped[date | None] = mapped_column(Date)
    source_document_id: Mapped[str | None] = mapped_column(String(32))
    provenance_id: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)

    __table_args__ = (Index("ix_kg_lookup", "patient_id", "source_type", "source_id"),)


# ----------------------------- Provenance -----------------------------

PROVENANCE_LABELS = [
    "provider_verified", "imported_from_authorised_provider", "extracted_from_uploaded_document",
    "patient_reported", "caregiver_reported", "ai_inferred_relationship", "requires_review", "conflict_detected",
    "doctor_added", "synthetic_demo",
]

class Provenance(Base):
    __tablename__ = "provenance"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id"), nullable=False, index=True)
    source_type: Mapped[str] = mapped_column(String(64), default="")
    source_name: Mapped[str] = mapped_column(String(512), default="")
    source_document_id: Mapped[str | None] = mapped_column(ForeignKey("medical_documents.id"))
    source_date: Mapped[date | None] = mapped_column(Date)
    extracted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    supplied_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    supplied_by_label: Mapped[str] = mapped_column(String(255), default="")
    verified_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    verification_status: Mapped[str] = mapped_column(String(32), default="requires_review")
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    evidence_location: Mapped[str] = mapped_column(String(255), default="")
    original_text: Mapped[str] = mapped_column(Text, default="")
    label: Mapped[str] = mapped_column(String(48), default="requires_review")
    related_event_ids: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)


# ----------------------------- Integrity engine -----------------------------

CONFLICT_TYPES = [
    "duplicate_document", "duplicate_event", "conflicting_lab_value", "inconsistent_date",
    "unit_mismatch", "medication_name_inconsistency", "dosage_inconsistency",
    "contradictory_history", "missing_date", "unreadable_information", "uncertain_entity",
    "unrelated_record_connected", "low_confidence_extraction",
]

class Conflict(Base):
    __tablename__ = "conflicts"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id"), nullable=False, index=True)
    conflict_type: Mapped[str] = mapped_column(String(48), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    severity: Mapped[str] = mapped_column(String(16), default="medium")  # low|medium|high
    status: Mapped[str] = mapped_column(String(16), default="open")  # open|resolved|dismissed
    source_a_type: Mapped[str] = mapped_column(String(64), default="")
    source_a_id: Mapped[str | None] = mapped_column(String(32))
    source_a_snapshot: Mapped[dict] = mapped_column(JSON, default=dict)
    source_a_document_id: Mapped[str | None] = mapped_column(String(32))
    source_a_date: Mapped[date | None] = mapped_column(Date)
    source_a_confidence: Mapped[float | None] = mapped_column(Float)
    source_b_type: Mapped[str] = mapped_column(String(64), default="")
    source_b_id: Mapped[str | None] = mapped_column(String(32))
    source_b_snapshot: Mapped[dict] = mapped_column(JSON, default=dict)
    source_b_document_id: Mapped[str | None] = mapped_column(String(32))
    source_b_date: Mapped[date | None] = mapped_column(Date)
    source_b_confidence: Mapped[float | None] = mapped_column(Float)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    detected_by: Mapped[str] = mapped_column(String(32), default="integrity_engine")
    requires_review: Mapped[bool] = mapped_column(Boolean, default=True)

    resolutions: Mapped[list["ConflictResolution"]] = relationship(back_populates="conflict", cascade="all, delete-orphan")


class ConflictResolution(Base):
    __tablename__ = "conflict_resolutions"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    conflict_id: Mapped[str] = mapped_column(ForeignKey("conflicts.id"), nullable=False, index=True)
    resolution_type: Mapped[str] = mapped_column(String(32), nullable=False)  # confirm_a|confirm_b|corrected|dismissed|merged
    resolution_note: Mapped[str] = mapped_column(Text, default="")
    chosen_value: Mapped[dict | None] = mapped_column(JSON)
    preserved_original: Mapped[dict | None] = mapped_column(JSON)
    resolved_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    resolved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)

    conflict: Mapped[Conflict] = relationship(back_populates="resolutions")


# ----------------------------- Notifications & audit -----------------------------

class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    patient_id: Mapped[str | None] = mapped_column(String(32))
    type: Mapped[str] = mapped_column(String(48), default="info")
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    body: Mapped[str] = mapped_column(Text, default="")
    link: Mapped[str] = mapped_column(String(512), default="")
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)


class AuditEvent(Base):
    __tablename__ = "audit_events"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    actor_user_id: Mapped[str | None] = mapped_column(String(32), index=True)
    actor_role: Mapped[str] = mapped_column(String(32), default="")
    actor_name: Mapped[str] = mapped_column(String(255), default="")
    action: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(64), default="")
    resource_id: Mapped[str | None] = mapped_column(String(32))
    patient_id: Mapped[str | None] = mapped_column(String(32), index=True)
    ip_address: Mapped[str] = mapped_column(String(64), default="")
    user_agent: Mapped[str] = mapped_column(String(255), default="")
    success: Mapped[bool] = mapped_column(Boolean, default=True)
    event_metadata: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False, index=True)

    __table_args__ = (Index("ix_audit_patient_time", "patient_id", "created_at"),)


# ----------------------------- AI conversations -----------------------------

class AIConversation(Base):
    __tablename__ = "ai_conversations"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id"), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(255), default="Medical history question")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)

    messages: Mapped[list["AIMessage"]] = relationship(back_populates="conversation", cascade="all, delete-orphan")


class AIMessage(Base):
    __tablename__ = "ai_messages"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("ai_conversations.id"), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(16), nullable=False)  # user|assistant
    content: Mapped[str] = mapped_column(Text, nullable=False)
    citations: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)

    conversation: Mapped[AIConversation] = relationship(back_populates="messages")


class ContextBrief(Base):
    __tablename__ = "context_briefs"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id"), nullable=False, index=True)
    created_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    title: Mapped[str] = mapped_column(String(255), default="Consultation context brief")
    content: Mapped[dict] = mapped_column(JSON, default=dict)
    share_selection: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(16), default="draft")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)


# ----------------------------- Integrations -----------------------------

class IntegrationConfig(Base):
    __tablename__ = "integration_configs"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)  # abdm | lab_demo | email | speech | translation
    provider: Mapped[str] = mapped_column(String(64), default="")
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    sandbox: Mapped[bool] = mapped_column(Boolean, default=True)
    config: Mapped[dict] = mapped_column(JSON, default=dict)  # NON-secret config only; secrets live in env
    status: Mapped[str] = mapped_column(String(32), default="not_configured")  # not_configured|sandbox_mock|configured|error
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)


class ABDMConsent(Base):
    __tablename__ = "abdm_consents"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id"), nullable=False, index=True)
    abha_id: Mapped[str] = mapped_column(String(64), default="")
    consent_id: Mapped[str] = mapped_column(String(128), default="")
    purpose: Mapped[str] = mapped_column(String(255), default="")
    hi_types: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(32), default="requested")  # requested|granted|revoked|expired
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)



class CareTask(Base):
    """Family/caregiver shared care task. Scoped by patient sharing; not clinical advice."""
    __tablename__ = "care_tasks"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patient_profiles.id"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    due_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(16), default="open")  # open|done|cancelled
    created_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    assigned_to: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)


class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

