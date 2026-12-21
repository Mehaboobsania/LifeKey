"""Emergency PIN break-glass access (responders without a LIFEKEY account).

A responder who has no account needs BOTH the patient's QR token and the patient's
personal emergency PIN, plus their own name, a reason and an explicit attestation.
Wrong PINs are counted; 5 wrong attempts lock PIN access temporarily. Successful
sessions are restricted, short-lived, audited, notified and revocable by the patient.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from conftest import API, auth, login, register


def _patient(client, email="pat@example.com"):
    register(client, email=email, role="patient", full_name="Pat", first_name="Pat", last_name="X")
    tok = login(client, email, "Password123!")
    token = client.get(f"{API}/patients/me/qr", headers=auth(tok)).json()["access_url"].split("token=")[1]
    return tok, token


def _break_glass(client, token, pin="2580", **over):
    body = {
        "token": token, "pin": pin, "responder_name": "Paramedic Rao",
        "responder_organisation": "City Ambulance",
        "reason": "Unconscious at scene, need allergies and medicines",
        "attestation": True,
    }
    body.update(over)
    return client.post(f"{API}/emergency/break-glass", json=body)


def test_pin_set_status_change_remove(client):
    tok, _ = _patient(client)
    # endpoints require authentication
    assert client.get(f"{API}/emergency/pin/status").status_code == 401
    assert client.post(f"{API}/emergency/pin", json={"pin": "2580"}).status_code == 401
    assert client.delete(f"{API}/emergency/pin").status_code == 401

    st = client.get(f"{API}/emergency/pin/status", headers=auth(tok)).json()
    assert st["enabled"] is False and st["locked"] is False

    # weak, trivial or malformed PINs are rejected
    for bad in ["0000", "1111", "1234", "4321", "123456", "12ab", "123", "123456789", "     "]:
        r = client.post(f"{API}/emergency/pin", headers=auth(tok), json={"pin": bad})
        assert r.status_code in (400, 422), (bad, r.status_code, r.text)

    r = client.post(f"{API}/emergency/pin", headers=auth(tok), json={"pin": "2580"})
    assert r.status_code == 200, r.text
    assert r.json()["enabled"] is True
    # the PIN itself is never echoed back or stored in plain text
    assert "2580" not in r.text
    st = client.get(f"{API}/emergency/pin/status", headers=auth(tok)).json()
    assert st["enabled"] is True and st["set_at"]

    # change PIN
    assert client.post(f"{API}/emergency/pin", headers=auth(tok), json={"pin": "909172"}).status_code == 200
    # audit records set + change, never the PIN value
    audit = client.get(f"{API}/audit", headers=auth(tok)).json()
    pin_events = [e for e in audit if e["action"] == "emergency_pin_set"]
    assert len(pin_events) == 2
    assert "2580" not in str(audit) and "909172" not in str(audit)

    # remove PIN
    r = client.delete(f"{API}/emergency/pin", headers=auth(tok))
    assert r.status_code == 200 and r.json()["enabled"] is False
    assert client.get(f"{API}/emergency/pin/status", headers=auth(tok)).json()["enabled"] is False
    assert any(e["action"] == "emergency_pin_removed" for e in client.get(f"{API}/audit", headers=auth(tok)).json())


def test_pin_requires_patient_profile(client):
    register(client, email="em@example.com", role="emergency_medical", full_name="EMT")
    emtok = login(client, "em@example.com", "Password123!")
    assert client.post(f"{API}/emergency/pin", headers=auth(emtok), json={"pin": "2580"}).status_code == 404


def test_break_glass_with_pin_opens_restricted_session(client):
    tok, qr_token = _patient(client)

    # PIN not enabled yet -> refused without exposing anything
    r = _break_glass(client, qr_token)
    assert r.status_code == 403 and "not enabled" in r.json()["detail"].lower()
    assert "allergies" not in r.text.lower()

    assert client.post(f"{API}/emergency/pin", headers=auth(tok), json={"pin": "2580"}).status_code == 200

    # public resolve still returns no medical data, and now says a PIN is enabled
    res = client.get(f"{API}/emergency/resolve", params={"token": qr_token}).json()
    assert res["resolved"] is True and res["pin_enabled"] is True and res["requires_authentication"] is True
    assert "allerg" not in str(res).lower() and "Paramedic" not in str(res)

    # attestation, responder name and reason are all mandatory
    assert _break_glass(client, qr_token, attestation=False).status_code == 400
    assert _break_glass(client, qr_token, responder_name="").status_code == 422
    assert _break_glass(client, qr_token, reason="").status_code == 422
    assert _break_glass(client, qr_token, reason="x").status_code == 422
    # malformed PIN
    assert _break_glass(client, qr_token, pin="12").status_code == 422

    # wrong QR token + PIN -> generic refusal, nothing created
    assert _break_glass(client, "not-a-real-token-123").status_code == 400

    # valid QR + PIN, with NO Authorization header at all
    r = _break_glass(client, qr_token)
    assert r.status_code == 200, r.text
    s = r.json()
    assert s["session_token"] and s["expires_at"] and s["patient_code"]
    assert "2580" not in r.text
    # expiry is timezone-aware UTC
    exp = datetime.fromisoformat(s["expires_at"].replace("Z", "+00:00"))
    assert exp.tzinfo is not None and exp > datetime.now(timezone.utc)

    # profile opens with only the session token (no account)
    prof = client.get(f"{API}/emergency/profile", params={"session_token": s["session_token"]})
    assert prof.status_code == 200
    p = prof.json()["profile"]
    assert "allergies" in p and "current_and_recent_medications" in p and "documented_conditions" in p
    assert "stored_path" not in prof.text and "ocr_text" not in prof.text

    # logged, notified, listed with the access method
    audit = client.get(f"{API}/audit", headers=auth(tok)).json()
    granted = [e for e in audit if e["action"] == "emergency_access_granted"]
    assert granted and granted[-1]["metadata"].get("method") == "emergency_pin"
    assert "Paramedic Rao (City Ambulance)" == granted[-1]["metadata"].get("professional")
    notifs = client.get(f"{API}/notifications", headers=auth(tok)).json()
    assert any(n["type"] == "emergency_access" and "emergency PIN" in n["title"] for n in notifs)
    sessions = client.get(f"{API}/emergency/sessions", headers=auth(tok)).json()
    last = sessions[0]
    assert last["access_method"] == "emergency_pin"
    assert last["professional"].startswith("Paramedic Rao")

    # the patient can revoke the PIN-opened session
    assert client.post(f"{API}/emergency/revoke", headers=auth(tok), params={"session_id": last["id"]}).status_code == 200
    assert client.get(f"{API}/emergency/profile", params={"session_token": s["session_token"]}).status_code == 401


def test_break_glass_wrong_pin_lockout_and_recovery(client, db):
    tok, qr_token = _patient(client)
    assert client.post(f"{API}/emergency/pin", headers=auth(tok), json={"pin": "2580"}).status_code == 200

    for i in range(5):
        r = _break_glass(client, qr_token, pin="9999")
        assert r.status_code == 403, r.text
        assert "incorrect" in r.json()["detail"].lower()

    # counter is persisted, PIN access is locked even for the correct PIN
    st = client.get(f"{API}/emergency/pin/status", headers=auth(tok)).json()
    assert st["locked"] is True and st["locked_until"]
    r = _break_glass(client, qr_token, pin="2580")
    assert r.status_code == 423
    assert "locked" in r.json()["detail"].lower() or "temporarily locked" in r.json()["detail"].lower()

    # no session was ever opened by the wrong attempts
    sessions = client.get(f"{API}/emergency/sessions", headers=auth(tok)).json()
    assert not [s for s in sessions if s["status"] == "active"]
    audit = client.get(f"{API}/audit", headers=auth(tok)).json()
    denied = [e for e in audit if e["action"] == "emergency_access_denied"]
    assert len(denied) >= 6  # 5 wrong PINs + 1 locked attempt

    # once the lock window passes, the correct PIN works again (lock is temporary)
    from app.models import PatientProfile

    profile = db.query(PatientProfile).first()
    assert profile is not None and profile.emergency_pin_hash
    profile.emergency_pin_locked_until = datetime.now(timezone.utc) - timedelta(minutes=1)
    db.commit()

    r = _break_glass(client, qr_token, pin="2580")
    assert r.status_code == 200, r.text
    st = client.get(f"{API}/emergency/pin/status", headers=auth(tok)).json()
    assert st["locked"] is False and st["failed_attempts"] == 0
