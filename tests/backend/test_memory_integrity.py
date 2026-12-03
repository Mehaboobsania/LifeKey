"""Conflict detection (unit/name/dosage/date), provenance, completeness, persistence, export, doctor."""
from __future__ import annotations

from conftest import API, auth, login, register

# ---------- integrity unit tests (service level) ----------
def test_normalize_unit():
    from app.services.integrity import normalize_unit

    assert normalize_unit("mg/dL") == "mg/dl"
    assert normalize_unit("mcg") == normalize_unit("µg")
    assert normalize_unit("%") == "%"


def test_normalize_medication_name():
    from app.services.integrity import normalize_name

    assert normalize_name("Metformin 500 mg tablet") == normalize_name("metformin")


def test_unit_mismatch_detection(client):
    register(client, email="p@example.com", role="patient", full_name="P", first_name="P", last_name="X")
    tok = login(client, "p@example.com", "Password123!")
    client.post(f"{API}/lab-results", headers=auth(tok), json={"test_name": "Glucose", "value": "100", "unit": "mg/dL", "result_date": "2024-01-01"})
    client.post(f"{API}/lab-results", headers=auth(tok), json={"test_name": "Glucose", "value": "5.5", "unit": "mmol/L", "result_date": "2024-01-02"})
    # trigger integrity via a doc upload
    import io
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    buf = io.BytesIO(); c = canvas.Canvas(buf, pagesize=A4); c.drawString(50, 800, "Lab report date 2024-01-03"); c.showPage(); c.save()
    client.post(f"{API}/documents", headers=auth(tok), files={"file": ("l.pdf", buf.getvalue(), "application/pdf")})
    conflicts = client.get(f"{API}/conflicts", headers=auth(tok)).json()
    assert any(c["conflict_type"] == "unit_mismatch" for c in conflicts) or any(c["conflict_type"] == "conflicting_lab_value" for c in conflicts)


def test_completeness_index(client):
    register(client, email="p@example.com", role="patient", full_name="P", first_name="P", last_name="X", date_of_birth="1985-04-12")
    tok = login(client, "p@example.com", "Password123!")
    client.post(f"{API}/allergies", headers=auth(tok), json={"allergen": "Penicillin"})
    r = client.get(f"{API}/completeness", headers=auth(tok)).json()
    assert r["is_clinical_health_score"] is False
    assert "NOT" in r["note"] or "not" in r["note"].lower()
    assert 0 <= r["completeness_index"] <= 100
    assert isinstance(r["missing_categories"], list)
    assert "timeline_gaps" in r and "unresolved_conflicts" in r and "unverified_information" in r


def test_historical_comparison(client):
    register(client, email="p@example.com", role="patient", full_name="P", first_name="P", last_name="X")
    tok = login(client, "p@example.com", "Password123!")
    client.post(f"{API}/lab-results", headers=auth(tok), json={"test_name": "HbA1c", "value": "6.2", "unit": "%", "result_date": "2023-06-01"})
    client.post(f"{API}/lab-results", headers=auth(tok), json={"test_name": "HbA1c", "value": "5.9", "unit": "%", "result_date": "2024-06-10"})
    r = client.get(f"{API}/lab-history/HbA1c", headers=auth(tok)).json()
    assert len(r["series"]) == 2
    assert r["series"][0]["unit"] == "%"
    assert "no clinical prediction" in r["note"].lower() or "not" in r["note"].lower()


def test_context_brief(client):
    register(client, email="p@example.com", role="patient", full_name="P", first_name="P", last_name="X")
    tok = login(client, "p@example.com", "Password123!")
    client.post(f"{API}/allergies", headers=auth(tok), json={"allergen": "Penicillin"})
    client.post(f"{API}/medications", headers=auth(tok), json={"name": "Metformin", "dosage": "500 mg"})
    b = client.post(f"{API}/briefs", headers=auth(tok)).json()
    assert b["content"]["documented_allergies"]
    assert b["content"]["current_and_recent_medications"]
    assert "unresolved_conflicts" in b["content"]
    # share selection
    sel = client.put(f"{API}/briefs/{b['id']}/share-selection", headers=auth(tok), json={"share_selection": ["documented_allergies"]}).json()
    assert sel["share_selection"] == ["documented_allergies"]
    # pdf
    pdf = client.get(f"{API}/briefs/{b['id']}/pdf", headers=auth(tok))
    assert pdf.status_code == 200 and pdf.headers["content-type"] == "application/pdf" and pdf.content[:4] == b"%PDF"


def test_export(client):
    register(client, email="p@example.com", role="patient", full_name="P", first_name="P", last_name="X")
    tok = login(client, "p@example.com", "Password123!")
    client.post(f"{API}/medications", headers=auth(tok), json={"name": "Metformin"})
    assert client.get(f"{API}/export/json", headers=auth(tok)).json()["medications"]
    assert client.get(f"{API}/export/csv", headers=auth(tok)).status_code == 200
    fhir = client.get(f"{API}/export/fhir", headers=auth(tok)).json()
    assert fhir["resourceType"] == "Bundle"
    pdf = client.get(f"{API}/export/pdf", headers=auth(tok))
    assert pdf.content[:4] == b"%PDF"


def test_data_persistence(client, tmp_path):
    """Data persists in DB; not reset on new session."""
    register(client, email="p@example.com", role="patient", full_name="P", first_name="P", last_name="X")
    tok = login(client, "p@example.com", "Password123!")
    client.post(f"{API}/events", headers=auth(tok), json={"event_type": "symptom", "title": "Persistent headache", "event_date": "2024-01-01"})
    # new login (new token) sees same data
    tok2 = login(client, "p@example.com", "Password123!")
    tl = client.get(f"{API}/timeline", headers=auth(tok2)).json()
    assert any(e["title"] == "Persistent headache" for e in tl)


def test_doctor_workflow(client):
    register(client, email="pat@example.com", role="patient", full_name="Pat", first_name="Pat", last_name="X")
    ptok = login(client, "pat@example.com", "Password123!")
    pid = client.get(f"{API}/patients/me", headers=auth(ptok)).json()["id"]
    register(client, email="doc@example.com", role="doctor", full_name="Dr Doc")
    dtok = login(client, "doc@example.com", "Password123!")
    # doctor profile
    assert client.get(f"{API}/doctor/me", headers=auth(dtok)).status_code == 200
    # grant
    client.post(f"{API}/consent", headers=auth(ptok), json={"grantee_email": "doc@example.com", "scope": ["*"], "purpose": "care"})
    # add consultation note
    n = client.post(f"{API}/doctor/patients/{pid}/notes", headers=auth(dtok), json={"title": "Follow-up", "notes": "Stable.", "consultation_date": "2024-06-10"}).json()
    assert n["status"] == "added"
    # add prescription
    rx = client.post(f"{API}/prescriptions", params={"patient_id": pid}, headers=auth(dtok), json={"medication_name": "Amlodipine", "dosage": "5 mg", "frequency": "once daily"}).json()
    assert rx["verification_status"] == "doctor_added"
    # context brief
    b = client.post(f"{API}/briefs", params={"patient_id": pid}, headers=auth(dtok)).json()
    assert b["content"]["patient"]["patient_code"]
    # doctor quick share
    s = client.post(f"{API}/doctor/patients/{pid}/share-summary", headers=auth(dtok), json={"title": "Summary", "structured": {"x": 1}}).json()
    assert s["status"] == "shared"
    # patient sees doctor-added events
    tl = client.get(f"{API}/timeline", headers=auth(ptok)).json()
    assert any(e["verification_status"] in ("provider_verified", "doctor_added") for e in tl)
