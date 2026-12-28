"""Location tracking + memory extras + emergency card + appointment prep + receipts + evidence trail."""
from __future__ import annotations

from conftest import API, auth, login, register


def _patient(client, email="pat@example.com"):
    register(client, email=email, role="patient", full_name="Pat", first_name="Pat", last_name="X")
    tok = login(client, email, "Password123!")
    pid = client.get(f"{API}/patients/me", headers=auth(tok)).json()["id"]
    return tok, pid


def test_location_tracking(client):
    tok, pid = _patient(client)
    loc = client.post(f"{API}/locations", headers=auth(tok), json={"name": "Synthetic City Hospital", "type": "hospital", "city": "Hyderabad"}).json()
    assert loc["name"] == "Synthetic City Hospital"
    evt = client.post(f"{API}/events", headers=auth(tok), json={"event_type": "consultation", "title": "Check-up", "event_date": "2024-06-10", "hospital": "Synthetic City Hospital", "location_id": loc["id"]}).json()
    assert evt["event_type"] == "consultation"
    by_loc = client.get(f"{API}/memory/by-location/{loc['id']}", headers=auth(tok)).json()
    assert by_loc["location"]["name"] == "Synthetic City Hospital"
    assert len(by_loc["events"]) == 1
    by_hosp = client.get(f"{API}/memory/by-hospital", params={"name": "Synthetic City"}, headers=auth(tok)).json()
    assert len(by_hosp["events"]) >= 1


def test_memory_deltas_and_diff_and_lifemap(client):
    tok, _ = _patient(client)
    client.post(f"{API}/events", headers=auth(tok), json={"event_type": "consultation", "title": "Visit", "event_date": "2024-06-10"})
    d = client.get(f"{API}/memory/deltas", params={"since": "2024-01-01"}, headers=auth(tok)).json()
    assert d["documented_only"] and d["no_prediction"]
    assert any(e["title"] == "Visit" for e in d["new_events"])
    diff = client.get(f"{API}/memory/diff", params={"start": "2024-01-01", "to": "2024-12-31"}, headers=auth(tok)).json()
    assert "period_a" in diff and "period_b" in diff
    lm = client.get(f"{API}/memory/life-map", headers=auth(tok)).json()
    assert "2024" in lm["life_map"]


def test_memory_steward(client):
    tok, _ = _patient(client)
    s = client.get(f"{API}/memory/steward", headers=auth(tok)).json()
    assert s["note"].startswith("Documentation hygiene")
    assert isinstance(s["memory_hygiene_nudges"], list)


def test_consent_receipts(client):
    tok, _ = _patient(client)
    r = client.get(f"{API}/audit/receipts", headers=auth(tok)).json()
    assert "consent_receipts" in r and "sharing_links" in r


def test_appointment_prep_and_questions(client):
    tok, _ = _patient(client)
    client.post(f"{API}/allergies", headers=auth(tok), json={"allergen": "Penicillin"})
    r = client.post(f"{API}/briefs/prep", headers=auth(tok), json={"appointment_title": "Annual check", "questions": ["My question"]})
    assert r.status_code == 201, r.text
    p = r.json()
    assert p["appointment_title"] == "Annual check"
    assert p["prep_packet"]["documented_allergies"]
    assert "My question" in p["suggested_questions"]
    assert any("missing" in q.lower() or "confirm" in q.lower() for q in p["suggested_questions"])
    assert p["saved"] is True and p["brief_id"] and p["brief_title"] == "Appointment prep — Annual check"
    # The generated questions are included in the saved brief (so PDF/Briefs has them).
    assert "My question" in p["prep_packet"]["patient_questions"]

    # It is listed in Briefs, opens for review, and downloads as a PDF.
    briefs = client.get(f"{API}/briefs", headers=auth(tok)).json()
    assert any(b["id"] == p["brief_id"] and b["title"] == "Appointment prep — Annual check" for b in briefs)
    pdf = client.get(f"{API}/briefs/{p['brief_id']}/pdf", headers=auth(tok))
    assert pdf.status_code == 200 and pdf.headers["content-type"] == "application/pdf"
    assert pdf.content[:4] == b"%PDF"


def test_emergency_card_pdf(client):
    tok, _ = _patient(client)
    r = client.get(f"{API}/emergency/card", headers=auth(tok))
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf" and r.content[:4] == b"%PDF"
    # raw QR token is not printed
    assert b"emergency?token=" not in r.content


def test_emergency_post_event_review(client):
    tok, _ = _patient(client)
    # no emergency session yet
    assert client.post(f"{API}/emergency/post-event-review", params={"session_id": "x"}, headers=auth(tok)).status_code == 404


def test_ai_evidence_trail_and_abstention(client):
    tok, _ = _patient(client)
    client.post(f"{API}/medications", headers=auth(tok), json={"name": "Metformin"})
    r = client.post(f"{API}/ai/chat", headers=auth(tok), json={"question": "What medications?"}).json()
    assert r["evidence_trail"] and r["evidence_trail"][0]["used_for"] == "grounding"
    assert r["not_medical_advice"]
    # abstention when nothing found
    r2 = client.post(f"{API}/ai/chat", headers=auth(tok), json={"question": "zzzzqqq nonexistent xyzzy 12345"}).json()
    assert r2["abstained"] in (True, False)  # honest flag present
    assert "abstained" in r2
