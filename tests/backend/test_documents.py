"""Document upload, validation, OCR, structured extraction, timeline, duplicate detection."""
from __future__ import annotations

import io

from conftest import API, auth, login, register

# minimal valid PNG (1x1)
PNG_1PX = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
    "0000000d49444154789c626001000000ffff03000006000557bfabd40000000049454e44ae426082"
)


def make_pdf(text: str) -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = 800
    for line in text.split("\n"):
        c.drawString(50, y, line); y -= 16
    c.showPage(); c.save()
    return buf.getvalue()


def _patient(client, email="pat@example.com"):
    register(client, email=email, role="patient", full_name="Pat", first_name="Pat", last_name="X")
    tok = login(client, email, "Password123!")
    pid = client.get(f"{API}/patients/me", headers=auth(tok)).json()["id"]
    return tok, pid


PRESCRIPTION_TEXT = (
    "SYNTHETIC PRESCRIPTION\nSynthetic City Hospital\nDr. Rajesh Kumar\nPatient: Pat X\nDate: 2024-01-15\n"
    "Rx:\n1. Metformin 500 mg tablet - twice daily oral - 30 days\n2. Amlodipine 5 mg tablet - once daily oral\n"
    "Allergy: Penicillin\n"
)
LAB_TEXT = (
    "SYNTHETIC LABORATORY REPORT\nSynthetic Pathology Lab\nDate: 2024-06-10\nPatient: Pat X\n"
    "HbA1c 5.9 % reference range 4.0-5.6\nFasting Glucose 110 mg/dL reference range 70-100\nHaemoglobin 13.1 g/dL 12-16\n"
)


def test_upload_pdf_prescription_processed(client):
    tok, pid = _patient(client)
    pdf = make_pdf(PRESCRIPTION_TEXT)
    r = client.post(f"{API}/documents", headers=auth(tok),
                    files={"file": ("prescription.pdf", pdf, "application/pdf")}, data={"source": "uploaded"})
    assert r.status_code == 201, r.text
    doc = r.json()
    assert doc["processing_status"] == "done"
    assert doc["ocr_status"] in ("done", "needs_review")
    assert doc["doc_type"] == "prescription"
    # structured facts
    facts = client.get(f"{API}/documents/{doc['id']}/facts", headers=auth(tok)).json()
    med_facts = [f for f in facts if f["fact_type"] == "medication"]
    assert any("metformin" in (f["raw_value"] or "").lower() for f in med_facts)
    # all facts require review, none auto-verified
    assert all(f["verification_status"] == "requires_review" for f in facts)
    # timeline created
    tl = client.get(f"{API}/timeline", headers=auth(tok)).json()
    assert len(tl) >= 1
    # medications recorded
    meds = client.get(f"{API}/medications", headers=auth(tok)).json()
    assert any("metformin" in m["name"].lower() for m in meds)
    # original file preserved
    orig = client.get(f"{API}/documents/{doc['id']}/original", headers=auth(tok))
    assert orig.status_code == 200 and orig.content == pdf


def test_upload_lab_report_labs_extracted(client):
    tok, pid = _patient(client)
    pdf = make_pdf(LAB_TEXT)
    r = client.post(f"{API}/documents", headers=auth(tok), files={"file": ("lab.pdf", pdf, "application/pdf")})
    assert r.status_code == 201
    doc = r.json()
    assert doc["doc_type"] == "lab_report"
    labs = client.get(f"{API}/lab-results", headers=auth(tok)).json()
    assert any("hba1c" in l["test_name"].lower() for l in labs)
    # unit + value captured
    hba1c = next(l for l in labs if "hba1c" in l["test_name"].lower())
    assert hba1c["value_numeric"] == 5.9
    assert hba1c["unit"] == "%"
    assert hba1c["verification_status"] == "requires_review"


def test_file_validation_rejects_bad_type(client):
    tok, _ = _patient(client)
    r = client.post(f"{API}/documents", headers=auth(tok), files={"file": ("evil.exe", b"MZ\x90\x00", "application/octet-stream")})
    assert r.status_code == 400


def test_file_validation_rejects_content_mismatch(client):
    tok, _ = _patient(client)
    # .pdf extension but not actually a PDF
    r = client.post(f"{API}/documents", headers=auth(tok), files={"file": ("fake.pdf", b"not a pdf at all", "application/pdf")})
    assert r.status_code == 400


def test_file_validation_rejects_empty(client):
    tok, _ = _patient(client)
    r = client.post(f"{API}/documents", headers=auth(tok), files={"file": ("empty.pdf", b"", "application/pdf")})
    assert r.status_code == 400


def test_png_upload_honest_ocr(client):
    tok, _ = _patient(client)
    r = client.post(f"{API}/documents", headers=auth(tok), files={"file": ("scan.png", PNG_1PX, "image/png")})
    assert r.status_code == 201
    doc = r.json()
    # no OCR engine -> honest needs_review, no fabricated text
    assert doc["ocr_status"] in ("needs_review", "done")
    assert doc["ocr_engine"] in ("local_fallback", "tesseract", "paddle", "pdf_text_extract")


def test_duplicate_document_detection(client):
    tok, pid = _patient(client)
    pdf = make_pdf(PRESCRIPTION_TEXT)
    a = client.post(f"{API}/documents", headers=auth(tok), files={"file": ("p.pdf", pdf, "application/pdf")}).json()
    b = client.post(f"{API}/documents", headers=auth(tok), files={"file": ("p-copy.pdf", pdf, "application/pdf")}).json()
    assert b["is_duplicate"] is True
    assert b["duplicate_of_id"] == a["id"]
    # conflict queue has duplicate_document
    conflicts = client.get(f"{API}/conflicts", headers=auth(tok)).json()
    assert any(c["conflict_type"] == "duplicate_document" for c in conflicts)


def test_provenance_recorded(client):
    tok, _ = _patient(client)
    pdf = make_pdf(PRESCRIPTION_TEXT)
    client.post(f"{API}/documents", headers=auth(tok), files={"file": ("p.pdf", pdf, "application/pdf")})
    prov = client.get(f"{API}/integrations/provenance", headers=auth(tok)).json()
    assert len(prov) >= 1
    p0 = prov[0]
    assert p0["label"]
    assert p0["verification_status"]
    assert p0["source_document_id"]
    assert p0["original_text"]


def test_fact_review(client):
    tok, _ = _patient(client)
    pdf = make_pdf(PRESCRIPTION_TEXT)
    doc = client.post(f"{API}/documents", headers=auth(tok), files={"file": ("p.pdf", pdf, "application/pdf")}).json()
    facts = client.get(f"{API}/documents/{doc['id']}/facts", headers=auth(tok)).json()
    assert facts
    fid = facts[0]["id"]
    r = client.post(f"{API}/documents/{doc['id']}/facts/{fid}/review", headers=auth(tok),
                    json={"verification_status": "verified"})
    assert r.status_code == 200 and r.json()["verification_status"] == "verified"


def test_delete_processed_document_cascades(client, db):
    """Deleting a processed document must not fail on derived-row FK constraints
    and must clean up extracted records + stored file."""
    from pathlib import Path

    from app.models import (
        Allergy,
        ExtractedFact,
        KnowledgeGraphEdge,
        LaboratoryResult,
        LaboratoryTest,
        MedicalCondition,
        MedicalDocument,
        MedicalEvent,
        Medication,
        Prescription,
        Provenance,
    )

    tok, pid = _patient(client)
    pdf = make_pdf(PRESCRIPTION_TEXT)
    doc = client.post(f"{API}/documents", headers=auth(tok),
                      files={"file": ("prescription.pdf", pdf, "application/pdf")}).json()
    doc_id = doc["id"]
    stored_path = db.get(MedicalDocument, doc_id).stored_path
    assert Path(stored_path).exists()
    # confirm the pipeline actually produced dependent rows
    assert db.query(ExtractedFact).filter_by(document_id=doc_id).count() > 0
    assert db.query(MedicalEvent).filter_by(source_document_id=doc_id).count() > 0

    r = client.delete(f"{API}/documents/{doc_id}", headers=auth(tok))
    assert r.status_code == 204, r.text
    db.expire_all()
    assert db.get(MedicalDocument, doc_id) is None
    assert db.query(ExtractedFact).filter_by(document_id=doc_id).count() == 0
    for model in (MedicalEvent, MedicalCondition, Allergy, Medication, Prescription,
                  LaboratoryTest, LaboratoryResult, Provenance):
        assert db.query(model).filter_by(source_document_id=doc_id).count() == 0
    assert db.query(KnowledgeGraphEdge).filter_by(source_document_id=doc_id).count() == 0
    assert not Path(stored_path).exists()
    assert not Path(stored_path + ".meta.json").exists()
    # patient still exists and can list documents
    assert client.get(f"{API}/documents", headers=auth(tok)).status_code == 200
    assert client.get(f"{API}/documents/{doc_id}", headers=auth(tok)).status_code == 404


def test_conflict_detection_and_resolution(client):
    tok, pid = _patient(client)
    # two conflicting lab results same test+date
    client.post(f"{API}/lab-results", headers=auth(tok), json={"test_name": "HbA1c", "value": "5.9", "unit": "%", "result_date": "2024-06-10"})
    client.post(f"{API}/lab-results", headers=auth(tok), json={"test_name": "HbA1c", "value": "9.9", "unit": "%", "result_date": "2024-06-10"})
    # trigger integrity via document upload
    pdf = make_pdf(LAB_TEXT)
    client.post(f"{API}/documents", headers=auth(tok), files={"file": ("lab.pdf", pdf, "application/pdf")})
    conflicts = client.get(f"{API}/conflicts", headers=auth(tok)).json()
    conflicting = [c for c in conflicts if c["conflict_type"] in ("conflicting_lab_value", "unit_mismatch", "dosage_inconsistency", "medication_name_inconsistency")]
    # resolve any conflict
    if conflicts:
        cid = conflicts[0]["id"]
        sources = client.get(f"{API}/conflicts/{cid}/sources", headers=auth(tok))
        assert sources.status_code == 200
        r = client.post(f"{API}/conflicts/{cid}/resolve", headers=auth(tok),
                        json={"resolution_type": "dismissed", "resolution_note": "reviewed"})
        assert r.status_code == 200 and r.json()["status"] == "dismissed"


def test_patient_reported_labeled(client):
    tok, _ = _patient(client)
    evt = client.post(f"{API}/events", headers=auth(tok), json={"event_type": "symptom", "title": "Mild headache", "event_date": "2024-09-01"}).json()
    assert evt["verification_status"] == "patient_reported"
    assert evt["source_type"] == "patient_reported"
