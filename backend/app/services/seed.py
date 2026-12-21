"""Synthetic demonstration seed data. NO real patient data. Idempotent."""
from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy.orm import Session

from app.core.security import generate_patient_code, hash_password
from app.models import (
    ALL_ROLES,
    ROLE_ADMIN,
    ROLE_CAREGIVER,
    ROLE_DOCTOR,
    ROLE_EMERGENCY,
    ROLE_FAMILY,
    ROLE_PATIENT,
    Allergy,
    CaregiverRelationship,
    Conflict,
    ConsentRecord,
    DoctorProfile,
    FamilyRelationship,
    LaboratoryResult,
    LaboratoryTest,
    Location,
    MedicalCondition,
    MedicalEvent,
    MedicalIdentity,
    Medication,
    PatientProfile,
    Role,
    User,
)
from app.services.emergency import create_or_regenerate_qr

DEMO_PASSWORD = "LifekeyDemo123!"
# Synthetic demo only: lets you try "no account? use the patient's emergency PIN" on a fresh local seed.
DEMO_EMERGENCY_PIN = "4826"

DEMO_USERS = [
    (ROLE_ADMIN, "admin@lifekey.demo", "Demo Administrator"),
    (ROLE_PATIENT, "patient@lifekey.demo", "Ananya Sharma"),
    (ROLE_DOCTOR, "doctor@lifekey.demo", "Dr. Rajesh Kumar"),
    (ROLE_FAMILY, "family@lifekey.demo", "Rohan Sharma"),
    (ROLE_CAREGIVER, "caregiver@lifekey.demo", "Meera Nair"),
    (ROLE_EMERGENCY, "emergency@lifekey.demo", "Emergency Responder"),
]

FULL_SCOPES = ["*"]


def seed_if_empty(db: Session) -> None:
    if db.query(User).count() > 0:
        return
    seed(db)


def seed(db: Session) -> None:
    # roles
    for role in ALL_ROLES:
        if not db.query(Role).filter(Role.id == role).first():
            db.add(Role(id=role, name=role, description=""))
    db.flush()

    users: dict[str, User] = {}
    for role, email, name in DEMO_USERS:
        u = User(email=email, hashed_password=hash_password(DEMO_PASSWORD), full_name=name, role=role, is_active=True)
        db.add(u)
        users[role] = u
    db.flush()

    # doctor profile
    db.add(DoctorProfile(user_id=users[ROLE_DOCTOR].id, license_number="SYNTH-DOC-0001", specialization="General Medicine",
                         hospital="Synthetic City Hospital", verified=True))
    db.flush()

    # patient
    patient_user = users[ROLE_PATIENT]
    patient = PatientProfile(
        user_id=patient_user.id, patient_code=generate_patient_code(), first_name="Ananya", last_name="Sharma",
        date_of_birth=date(1985, 4, 12), gender="female", blood_group="O+", blood_group_verified=True,
        phone="+91-9000000000", email=patient_user.email, city="Hyderabad", country="India",
        emergency_contact_name="Rohan Sharma", emergency_contact_phone="+91-9111111111", emergency_contact_relation="brother",
        preferred_language="en",
        emergency_pin_hash=hash_password(DEMO_EMERGENCY_PIN), emergency_pin_set_at=datetime.now(timezone.utc),
        preferences={"no_known_allergies": False, "no_surgeries": False, "family_history": "Mother: hypertension; Father: type 2 diabetes",
                     "emergency_policy": {"show_allergies": True, "show_medications": True, "show_conditions": True, "show_blood_group": True}},
    )
    db.add(patient); db.flush()
    db.add(MedicalIdentity(patient_id=patient.id, identity_code=patient.patient_code + "-SYNTH")); db.flush()
    try:
        create_or_regenerate_qr(db, patient, actor=patient_user)
    except Exception:
        pass

    # consents: doctor + family + caregiver
    db.add(ConsentRecord(patient_id=patient.id, grantee_user_id=users[ROLE_DOCTOR].id, grantee_role=ROLE_DOCTOR,
                         scope=FULL_SCOPES, record_ids=[], purpose="Clinical care", status="active"))
    db.add(ConsentRecord(patient_id=patient.id, grantee_user_id=users[ROLE_FAMILY].id, grantee_role=ROLE_FAMILY,
                         scope=["timeline", "medications", "appointments", "allergies"], record_ids=[], purpose="Family support", status="active"))
    db.add(ConsentRecord(patient_id=patient.id, grantee_user_id=users[ROLE_CAREGIVER].id, grantee_role=ROLE_CAREGIVER,
                         scope=["medications", "appointments"], record_ids=[], purpose="Caregiving", status="active"))
    # linked relationships for family/caregiver apps
    db.add(FamilyRelationship(patient_id=patient.id, member_user_id=users[ROLE_FAMILY].id, invited_email=users[ROLE_FAMILY].email,
                              relationship_type="sibling", status="active", accepted_at=datetime.now(timezone.utc)))
    db.add(CaregiverRelationship(patient_id=patient.id, member_user_id=users[ROLE_CAREGIVER].id, invited_email=users[ROLE_CAREGIVER].email,
                                 relationship_type="caregiver", status="active", accepted_at=datetime.now(timezone.utc)))
    db.flush()

    # clinical synthetic data
    db.add(Allergy(patient_id=patient.id, allergen="Penicillin", reaction="Rash", severity="moderate", verification_status="provider_verified"))
    db.add(MedicalCondition(patient_id=patient.id, name="Hypertension", status="active", onset_date=date(2018, 1, 1), verification_status="provider_verified"))
    db.add(MedicalCondition(patient_id=patient.id, name="Type 2 diabetes", status="active", onset_date=date(2020, 6, 1), verification_status="provider_verified"))
    db.add(Medication(patient_id=patient.id, name="Metformin", dosage="500 mg", frequency="twice daily", route="oral", start_date=date(2020, 6, 15), status="active", verification_status="provider_verified"))
    db.add(Medication(patient_id=patient.id, name="Amlodipine", dosage="5 mg", frequency="once daily", route="oral", start_date=date(2018, 2, 1), status="active", verification_status="provider_verified"))
    db.flush()

    hospital_loc = Location(name="Synthetic City Hospital", type="hospital", address="123 Synthetic Road", city="Hyderabad", country="India")
    lab_loc = Location(name="Synthetic Pathology Lab", type="lab", address="45 Synthetic Lane", city="Hyderabad", country="India")
    db.add(hospital_loc); db.add(lab_loc); db.flush()

    def evt(t, title, d, **kw):
        db.add(MedicalEvent(patient_id=patient.id, event_type=t, title=title, event_date=d,
                            verification_status=kw.get("verification_status", "provider_verified"),
                            source_type=kw.get("source_type", "provider_verified"), provider=kw.get("provider", ""), description=kw.get("description", ""),
                            hospital=kw.get("hospital", "Synthetic City Hospital"),
                            location_id=(lab_loc.id if kw.get("lab") else hospital_loc.id)))

    evt("consultation", "Routine check-up", date(2024, 1, 15), provider="Dr. Rajesh Kumar", description="Blood pressure review; medication adjusted.")
    evt("surgery", "Appendectomy", date(2010, 5, 20), description="Laparoscopic appendectomy.")
    evt("hospitalization", "Hospitalisation for hypertensive episode", date(2019, 11, 3))
    evt("consultation", "Diabetes follow-up", date(2024, 6, 10), provider="Dr. Rajesh Kumar", description="HbA1c reviewed.")
    evt("lab_test", "HbA1c 5.9 %", date(2024, 6, 10), lab=True, hospital="Synthetic Pathology Lab")
    evt("patient_reported", "Mild headache", date(2024, 9, 1), verification_status="patient_reported", source_type="patient_reported")
    db.flush()

    # lab series + a conflicting value
    for d, val in [(date(2023, 6, 1), 6.2), (date(2024, 6, 10), 5.9)]:
        test = LaboratoryTest(patient_id=patient.id, name="HbA1c"); db.add(test); db.flush()
        db.add(LaboratoryResult(patient_id=patient.id, test_id=test.id, test_name="HbA1c", value=str(val), value_numeric=val,
                                unit="%", result_date=d, verification_status="provider_verified", location_id=lab_loc.id))
    db.flush()

    # a seeded conflict to demonstrate the Conflict Resolution Queue (nothing silently overwritten)
    db.add(Conflict(patient_id=patient.id, conflict_type="conflicting_lab_value",
                    description="Conflicting HbA1c values recorded for 2024-06-10: 5.9 vs 6.1 (synthetic demo conflict).",
                    severity="high", status="open",
                    source_a_type="lab_result", source_a_snapshot={"value": "5.9", "unit": "%", "date": "2024-06-10"},
                    source_b_type="lab_result", source_b_snapshot={"value": "6.1", "unit": "%", "date": "2024-06-10"},
                    source_b_confidence=0.6, detected_by="integrity_engine", requires_review=True))
    db.flush()

    # synthetic documents (generated PDFs with embedded text; no real PHI)
    _seed_synthetic_documents(db, patient, users[ROLE_PATIENT])

    db.commit()


def _seed_synthetic_documents(db: Session, patient: PatientProfile, actor: User) -> None:
    from app.document_processing.storage import safe_store, sha256_bytes
    from app.models import MedicalDocument
    from app.services.documents import process_document

    docs = [
        ("Synthetic Prescription - Metformin", "prescription", _synthetic_prescription_pdf()),
        ("Synthetic Laboratory Report - HbA1c", "lab_report", _synthetic_lab_pdf()),
        ("Synthetic Discharge Summary", "discharge_summary", _synthetic_discharge_pdf()),
    ]
    for title, dtype, pdf_bytes in docs:
        digest = sha256_bytes(pdf_bytes)
        path, _ = safe_store(patient.id, title.replace(" ", "_") + ".pdf", pdf_bytes)
        doc = MedicalDocument(patient_id=patient.id, uploaded_by=actor.id, title=title, doc_type=dtype,
                              original_filename=title.replace(" ", "_") + ".pdf", stored_path=path, mime_type="application/pdf",
                              size_bytes=len(pdf_bytes), sha256=digest, source="demo", source_label="Synthetic demonstration record",
                              processing_status="pending", ocr_status="pending", verification_status="requires_review")
        db.add(doc); db.flush()
        try:
            process_document(db, doc, actor=actor)
        except Exception:
            pass


def _synthetic_prescription_pdf() -> bytes:
    import io

    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    buf = io.BytesIO(); c = canvas.Canvas(buf, pagesize=A4)
    text = (
        "SYNTHETIC PRESCRIPTION (DEMO - NOT REAL)\n"
        "Synthetic City Hospital\nDr. Rajesh Kumar, General Medicine\n"
        "Patient: Ananya Sharma\nDate: 2024-01-15\n\n"
        "Rx:\n1. Metformin 500 mg tablet - twice daily (BD) oral - 30 days\n"
        "2. Amlodipine 5 mg tablet - once daily (OD) oral - 30 days\n\n"
        "Allergy: Penicillin (rash)\nFollow-up in 4 weeks.\n"
    )
    y = 800
    for line in text.split("\n"):
        c.drawString(50, y, line); y -= 16
    c.showPage(); c.save()
    return buf.getvalue()


def _synthetic_lab_pdf() -> bytes:
    import io

    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    buf = io.BytesIO(); c = canvas.Canvas(buf, pagesize=A4)
    text = (
        "SYNTHETIC LABORATORY REPORT (DEMO - NOT REAL)\n"
        "Synthetic Pathology Lab\nPatient: Ananya Sharma\nDate: 2024-06-10\n\n"
        "Test                 Result   Unit     Reference Range\n"
        "HbA1c                5.9      %        4.0-5.6\n"
        "Fasting Glucose      110      mg/dL    70-100\n"
        "Haemoglobin          13.1     g/dL     12-16\n"
        "Creatinine           0.9      mg/dL    0.6-1.1\n"
    )
    y = 800
    for line in text.split("\n"):
        c.drawString(50, y, line); y -= 16
    c.showPage(); c.save()
    return buf.getvalue()


def _synthetic_discharge_pdf() -> bytes:
    import io

    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    buf = io.BytesIO(); c = canvas.Canvas(buf, pagesize=A4)
    text = (
        "SYNTHETIC DISCHARGE SUMMARY (DEMO - NOT REAL)\n"
        "Synthetic City Hospital\nPatient: Ananya Sharma\nAdmission: 2019-11-01\nDischarge: 2019-11-03\n"
        "Diagnosis: Hypertensive episode\nCourse: Stabilised.\nMedications: Amlodipine 5 mg OD.\nFollow-up in 2 weeks.\n"
    )
    y = 800
    for line in text.split("\n"):
        c.drawString(50, y, line); y -= 16
    c.showPage(); c.save()
    return buf.getvalue()





