"""Emergency access fallbacks when the QR link/token is unavailable.

- Patient code printed on the emergency card + emergency PIN (no account needed).
- Signed-in emergency professionals can look up a patient by phone number, patient
  code, or name + date of birth (identity only, audited) and then request access
  by patient code with a reason.
"""
from __future__ import annotations

from conftest import API, auth, login, register


def _patient(client, email="pat@example.com", phone="+91-9000000000"):
    register(client, email=email, role="patient", full_name="Pat Kumar", first_name="Pat", last_name="Kumar")
    tok = login(client, email, "Password123!")
    r = client.put(f"{API}/patients/me", headers=auth(tok), json={"phone": phone, "date_of_birth": "1985-04-12"})
    assert r.status_code == 200, r.text
    me = client.get(f"{API}/patients/me", headers=auth(tok)).json()
    qr = client.get(f"{API}/patients/me/qr", headers=auth(tok)).json()
    qr_token = qr["access_url"].split("token=")[1]
    return tok, me["patient_code"], qr_token


def _emergency(client, email="em@example.com"):
    register(client, email=email, role="emergency_medical", full_name="EMT Rao")
    return login(client, email, "Password123!")


def _break_glass(client, code, pin="4826", **over):
    body = {
        "token": code, "pin": pin, "responder_name": "Paramedic Rao",
        "responder_organisation": "City Ambulance",
        "reason": "Unconscious at scene, need allergies and medicines",
        "attestation": True,
    }
    body.update(over)
    return client.post(f"{API}/emergency/break-glass", json=body)


def test_resolve_accepts_patient_code(client):
    _tok, code, qr_token = _patient(client)
    # QR token still resolves
    r = client.get(f"{API}/emergency/resolve", params={"token": qr_token}).json()
    assert r["resolved"] is True and r["method"] == "qr" and r["patient_code"] == code
    # printed patient code resolves too (case-insensitive, with or without the dash)
    for variant in (code, code.lower(), code.replace("-", ""), " " + code + " "):
        r = client.get(f"{API}/emergency/resolve", params={"token": variant})
        assert r.status_code == 200, (variant, r.text)
        body = r.json()
        assert body["resolved"] is True and body["method"] == "patient_code"
        assert body["patient_code"] == code and body["pin_enabled"] is False
        # identity only — no medical data
        assert "Pat" not in r.text and "allerg" not in r.text.lower()
    # well-formed but unknown code -> 404 (same message as bad QR)
    r = client.get(f"{API}/emergency/resolve", params={"token": "LK-0000000000"})
    assert r.status_code == 404
    assert r.json()["detail"] == "Invalid, revoked, or expired QR link, or unknown patient code."


def test_break_glass_with_patient_code_and_pin(client):
    tok, code, _qr = _patient(client)
    # PIN not enabled yet -> refused, no medical data
    r = _break_glass(client, code)
    assert r.status_code == 403 and "not enabled" in r.json()["detail"].lower()
    assert client.post(f"{API}/emergency/pin", headers=auth(tok), json={"pin": "4826"}).status_code == 200

    # wrong patient code -> generic refusal
    assert _break_glass(client, "LK-0000000000").status_code == 400
    # typo'd PIN on a valid code -> incorrect PIN, no profile
    r = _break_glass(client, code, pin="9137")
    assert r.status_code == 403 and "incorrect" in r.json()["detail"].lower()

    # correct patient code (lowercase, no dash) + correct PIN -> session without any QR token or account
    r = _break_glass(client, code.lower().replace("-", ""))
    assert r.status_code == 200, r.text
    s = r.json()
    assert s["session_token"] and s["patient_code"] == code

    prof = client.get(f"{API}/emergency/profile", params={"session_token": s["session_token"]})
    assert prof.status_code == 200
    p = prof.json()["profile"]
    assert p["patient_code"] == code
    assert "allergies" in p and "current_and_recent_medications" in p
    assert "stored_path" not in prof.text and "ocr_text" not in prof.text

    # audit records the patient-code route + PIN method, and the patient is notified
    audit = client.get(f"{API}/audit", headers=auth(tok)).json()
    granted = [e for e in audit if e["action"] == "emergency_access_granted"]
    assert granted and granted[-1]["metadata"]["method"] == "emergency_pin"
    assert granted[-1]["metadata"]["subject_method"] == "patient_code"
    notifs = client.get(f"{API}/notifications", headers=auth(tok)).json()
    assert any(n["type"] == "emergency_access" and "emergency PIN" in n["title"] for n in notifs)
    sessions = client.get(f"{API}/emergency/sessions", headers=auth(tok)).json()
    assert sessions[0]["access_method"] == "emergency_pin"


def test_professional_can_request_access_with_patient_code(client):
    tok, code, _qr = _patient(client)
    emtok = _emergency(client)
    r = client.post(f"{API}/emergency/request-access", headers=auth(emtok),
                    json={"token": code, "reason": "Unconscious patient, no QR available"})
    assert r.status_code == 200, r.text
    s = r.json()
    assert s["session_token"] and s["patient_code"] == code
    prof = client.get(f"{API}/emergency/profile", params={"session_token": s["session_token"]})
    assert prof.status_code == 200
    audit = client.get(f"{API}/audit", headers=auth(tok)).json()
    granted = [e for e in audit if e["action"] == "emergency_access_granted"]
    assert granted[-1]["metadata"]["subject_method"] == "patient_code"

    # wrong code still refused for professionals too
    r = client.post(f"{API}/emergency/request-access", headers=auth(emtok),
                    json={"token": "LK-0000000000", "reason": "test lookup failure"})
    assert r.status_code == 400


def test_lookup_requires_privileged_role(client):
    _tok, code, _qr = _patient(client)
    # anonymous
    assert client.get(f"{API}/emergency/lookup", params={"q": code}).status_code == 401
    # a patient account cannot search other patients
    other_tok, _other_code, _other_qr = _patient(client, email="other@example.com", phone="+91-9888888888")
    r = client.get(f"{API}/emergency/lookup", headers=auth(other_tok), params={"q": code})
    assert r.status_code == 403
    assert "Pat" not in r.text


def test_lookup_by_code_phone_and_name_dob(client):
    tok, code, _qr = _patient(client)
    emtok = _emergency(client)

    # --- by patient code
    r = client.get(f"{API}/emergency/lookup", headers=auth(emtok), params={"q": code.lower()})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["method"] == "patient_code" and len(body["results"]) == 1
    hit = body["results"][0]
    assert hit["patient_code"] == code and hit["name"] == "Pat Kumar"
    assert hit["date_of_birth"] == "1985-04-12" and hit["pin_enabled"] is False
    assert set(hit.keys()) == {"patient_code", "name", "date_of_birth", "pin_enabled"}
    # identity only — no medical information in the response
    for word in ("allerg", "penicillin", "metformin", "condition", "medication"):
        assert word not in r.text.lower()

    # --- by phone (stored as +91-9000000000; search with spaces / local 10 digits)
    r = client.get(f"{API}/emergency/lookup", headers=auth(emtok), params={"q": "90000 00000"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["method"] == "phone"
    assert [x["patient_code"] for x in body["results"]] == [code]

    # --- name without DOB is refused (prevents name-only browsing)
    r = client.get(f"{API}/emergency/lookup", headers=auth(emtok), params={"q": "Pat Kumar"})
    assert r.status_code == 400 and "date of birth" in r.json()["detail"].lower()
    # --- short phone refused
    assert client.get(f"{API}/emergency/lookup", headers=auth(emtok), params={"q": "90000"}).status_code == 400
    # --- bad DOB refused
    assert client.get(f"{API}/emergency/lookup", headers=auth(emtok), params={"q": "Pat", "dob": "12-04-1985"}).status_code == 400

    # --- name + DOB works
    r = client.get(f"{API}/emergency/lookup", headers=auth(emtok), params={"q": "pat kumar", "dob": "1985-04-12"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["method"] == "name_dob" and [x["patient_code"] for x in body["results"]] == [code]
    # wrong DOB -> no results
    r = client.get(f"{API}/emergency/lookup", headers=auth(emtok), params={"q": "pat kumar", "dob": "1990-01-01"})
    assert r.status_code == 200 and r.json()["results"] == []

    # lookup alone NEVER opens medical data: the patient has no active session
    sessions = client.get(f"{API}/emergency/sessions", headers=auth(tok)).json()
    assert not [s for s in sessions if s["status"] == "active"]
    # every matched lookup is visible in the patient's audit history
    audit = client.get(f"{API}/audit", headers=auth(tok)).json()
    lookups = [e for e in audit if e["action"] == "emergency_patient_lookup"]
    assert len(lookups) >= 3
    assert any(e["actor_name"] == "EMT Rao" for e in lookups)
