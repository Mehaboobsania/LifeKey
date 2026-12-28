"""Pydantic schemas (request/response validation)."""
from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------------- Auth ----------------
class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=255)
    role: str = Field(default="patient")
    preferred_language: str = Field(default="en", max_length=16)
    agree_terms: bool = False
    # patient fields (optional at registration; can be completed in profile)
    first_name: str = ""
    last_name: str = ""
    date_of_birth: date | None = None

    @field_validator("role")
    @classmethod
    def role_valid(cls, v: str) -> str:
        from app.models import ALL_ROLES

        if v not in ALL_ROLES:
            raise ValueError(f"role must be one of {ALL_ROLES}")
        return v

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters.")
        if v.strip() != v or " " in v:
            raise ValueError("Password may not contain spaces.")
        return v


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    user_id: str
    full_name: str
    refresh_token: str | None = None


class UserOut(ORMModel):
    id: str
    email: str
    full_name: str
    role: str
    is_active: bool
    preferred_language: str
    created_at: datetime


# ---------------- Patient ----------------
class PatientProfileUpdate(BaseModel):
    first_name: str | None = None
    last_name: str | None = None
    date_of_birth: date | None = None
    gender: str | None = None
    blood_group: str | None = None
    phone: str | None = None
    email: str | None = None
    address: str | None = None
    city: str | None = None
    country: str | None = None
    emergency_contact_name: str | None = None
    emergency_contact_phone: str | None = None
    emergency_contact_relation: str | None = None
    preferred_language: str | None = None
    preferences: dict | None = None


class PatientProfileOut(ORMModel):
    id: str
    user_id: str
    patient_code: str
    first_name: str
    last_name: str
    date_of_birth: date | None
    gender: str
    blood_group: str
    blood_group_verified: bool
    phone: str
    email: str
    address: str
    city: str
    country: str
    emergency_contact_name: str
    emergency_contact_phone: str
    emergency_contact_relation: str
    preferred_language: str
    preferences: dict
    created_at: datetime
    updated_at: datetime


# ---------------- Medical event ----------------
class MedicalEventCreate(BaseModel):
    event_type: str
    title: str = Field(min_length=1, max_length=512)
    description: str = ""
    event_date: date | None = None
    end_date: date | None = None
    provider: str = ""
    hospital: str = ""
    source_type: str = "patient_reported"
    location_id: str | None = None


class MedicalEventOut(ORMModel):
    id: str
    patient_id: str
    event_type: str
    title: str
    description: str
    event_date: date | None
    end_date: date | None
    provider: str
    hospital: str
    verification_status: str
    source_type: str
    source_document_id: str | None
    created_at: datetime


# ---------------- Consent ----------------
class ConsentGrantRequest(BaseModel):
    grantee_user_id: str | None = None
    grantee_email: str | None = None
    grantee_role: str = ""
    scope: list[str] = Field(default_factory=lambda: ["timeline"])
    record_ids: list[str] = Field(default_factory=list)
    purpose: str = ""
    expires_at: datetime | None = None


class ConsentOut(ORMModel):
    id: str
    patient_id: str
    grantee_user_id: str | None
    grantee_role: str
    scope: list
    record_ids: list
    purpose: str
    status: str
    granted_at: datetime
    expires_at: datetime | None
    revoked_at: datetime | None


# ---------------- Documents ----------------
class DocumentOut(ORMModel):
    id: str
    patient_id: str
    title: str
    doc_type: str
    original_filename: str
    mime_type: str
    size_bytes: int
    source: str
    document_date: date | None
    page_count: int
    ocr_status: str
    ocr_engine: str
    ocr_confidence: float
    classification_confidence: float
    extraction_confidence: float
    processing_status: str
    verification_status: str
    is_duplicate: bool
    duplicate_of_id: str | None
    created_at: datetime


class ExtractedFactOut(ORMModel):
    id: str
    fact_type: str
    field_name: str
    value: dict
    raw_value: str
    confidence: float
    verification_status: str
    evidence_location: str
    page: int | None
    original_text: str
    correction: dict | None
    created_at: datetime


class FactReviewRequest(BaseModel):
    verification_status: str  # verified | corrected | rejected | requires_review
    correction: dict | None = None
    note: str = ""


# ---------------- Conflicts ----------------
class ConflictOut(ORMModel):
    id: str
    patient_id: str
    conflict_type: str
    description: str
    severity: str
    status: str
    source_a_type: str
    source_a_id: str | None
    source_a_snapshot: dict
    source_a_document_id: str | None
    source_a_date: date | None
    source_a_confidence: float | None
    source_b_type: str
    source_b_id: str | None
    source_b_snapshot: dict
    source_b_document_id: str | None
    source_b_date: date | None
    source_b_confidence: float | None
    detected_at: datetime
    requires_review: bool


class ConflictResolveRequest(BaseModel):
    resolution_type: str  # confirm_a | confirm_b | corrected | dismissed | merged
    resolution_note: str = ""
    chosen_value: dict | None = None


# ---------------- Emergency ----------------
class EmergencyRequestAccess(BaseModel):
    token: str
    reason: str = Field(min_length=3, max_length=1000)
    professional_name: str = ""


class EmergencyBreakGlassRequest(BaseModel):
    """Access by a responder who has no LIFEKEY account, using the patient's emergency PIN."""
    token: str = Field(min_length=8, max_length=512)
    pin: str = Field(min_length=4, max_length=8, pattern=r"^\d{4,8}$")
    responder_name: str = Field(min_length=2, max_length=160)
    responder_organisation: str = Field(default="", max_length=160)
    reason: str = Field(min_length=3, max_length=1000)
    attestation: bool = False


class EmergencyPinSet(BaseModel):
    pin: str = Field(min_length=4, max_length=8, pattern=r"^\d{4,8}$")


class EmergencyPublicSnapshotToggle(BaseModel):
    enabled: bool


class EmergencySessionOut(BaseModel):
    session_token: str
    expires_at: datetime
    patient_code: str
    scope: list[str]
    note: str


# ---------------- Consultation / translation ----------------
class ConsultationCreate(BaseModel):
    doctor_name: str = ""
    hospital: str = ""
    reason: str = ""
    language: str = "en"
    patient_language: str = "en"
    doctor_language: str = "en"
    patient_consent: bool = False
    doctor_consent: bool = False


class TurnCreate(BaseModel):
    speaker: str = "unknown"  # patient | doctor | unknown
    original_language: str = "en"
    original_text: str = Field(min_length=1, max_length=8000)
    target_language: str | None = None  # if None, infer from counterpart
    consent_confirmed: bool = False


class TranslationOut(BaseModel):
    original_text: str
    translated_text: str
    source_language: str
    target_language: str
    provider: str
    confidence: float
    uncertain: bool
    note: str = ""


class SummaryConfirmRequest(BaseModel):
    structured: dict | None = None  # optional edits before confirming
    note: str = ""


# ---------------- AI chat ----------------
class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    conversation_id: str | None = None


class Citation(BaseModel):
    document_id: str | None = None
    document_title: str = ""
    page: int | None = None
    source_date: date | None = None
    verification_status: str = ""
    evidence: str = ""


class ChatResponse(BaseModel):
    answer: str
    citations: list[Citation]
    grounded: bool
    not_medical_advice: str
    conversation_id: str
    ai_provider: str
    information_available: bool
    evidence_trail: list[dict] = []
    abstained: bool = False


# ---------------- Context brief ----------------
class BriefShareRequest(BaseModel):
    share_selection: list[str] = Field(default_factory=list)



class RefreshRequest(BaseModel):
    refresh_token: str



