"""Emergency QR workflow, time-limited access, revocation, logging, rate limiting."""
from __future__ import annotations

from conftest import API, auth, login, register


def _patient(client, email="pat@example.com"):
    register(client, email=email, role="patient", full_name="Pat", first_name="Pat", last_name="X")
    tok = login(client, email, "Password123!")
    pid = client.get(f"{API}/patients/me", headers=auth(tok)).json()["id"]
    return tok, pid


def _emergency(client):
    register(client, email="em@example.com", role="emergency_medical", full_name="EMT")
    return login(client, "em@example.com", "Password123!")


def test_emergency_qr_workflow(client):
    ptok, pid = _patient(client)
    qr = client.get(f"{API}/patients/me/qr", headers=auth(ptok)).json()
    assert qr["access_url"].startswith("/emergency?token=")
    token = qr["access_url"].split("token=")[1]
    # QR does NOT contain raw medical data
    assert "Pat" not in token and pid not in token

    # 1) resolve identity (no medical data)
    res = client.get(f"{API}/emergency/resolve", params={"token": token}).json()
    assert res["resolved"] is True and res["requires_authentication"] is True

    emtok = _emergency(client)
    # cannot request access without being authenticated
    assert client.post(f"{API}/emergency/request-access", json={"token": token, "reason": "cardiac arrest"}).status_code == 401
    # QR scan alone doesn't prove doctor; unauthenticated blocked; wrong role blocked
    # request access with reason
    sess = client.post(f"{API}/emergency/request-access", headers=auth(emtok),
                       json={"token": token, "reason": "Unconscious patient, need medications/allergies", "professional_name": "EMT"}).json()
    assert sess["session_token"]
    assert sess["expires_at"]
    # 6) restricted emergency profile
    prof = client.get(f"{API}/emergency/profile", params={"session_token": sess["session_token"]}).json()
    p = prof["profile"]
    assert "allergies" in p and "current_and_recent_medications" in p and "documented_conditions" in p
    assert p["not_documented_note"]
    assert "connectivity_fallback" in p
    # no raw documents
    assert "stored_path" not in str(p) and "ocr_text" not in str(p)
    # 7) access event logged + patient notified
    audit = client.get(f"{API}/audit", headers=auth(ptok)).json()
    assert any(e["action"] == "emergency_access_granted" for e in audit)
    notifs = client.get(f"{API}/notifications", headers=auth(ptok)).json()
    assert any(n["type"] == "emergency_access" for n in notifs)
    # emergency sessions listed for patient
    sessions = client.get(f"{API}/emergency/sessions", headers=auth(ptok)).json()
    assert len(sessions) >= 1


def test_emergency_resolve_accepts_full_qr_link(client):
    ptok, _ = _patient(client, email="qrl@example.com")
    qr = client.get(f"{API}/patients/me/qr", headers=auth(ptok)).json()
    full_link = f"http://192.168.1.20:3000{qr['access_url']}"
    r = client.get(f"{API}/emergency/resolve", params={"token": full_link})
    assert r.status_code == 200
    body = r.json()
    assert body["resolved"] is True and body["method"] == "qr"
    assert "Pat" not in str(body)
    # Invalid links stay rejected, never treated as a patient code.
    assert client.get(f"{API}/emergency/resolve", params={"token": "http://192.168.1.20:3000/emergency?token=bogus"}).status_code == 404


def test_emergency_requires_reason(client):
    ptok, _ = _patient(client)
    token = client.get(f"{API}/patients/me/qr", headers=auth(ptok)).json()["access_url"].split("token=")[1]
    emtok = _emergency(client)
    r = client.post(f"{API}/emergency/request-access", headers=auth(emtok), json={"token": token, "reason": ""})
    assert r.status_code == 422


def test_emergency_role_enforced(client):
    ptok, _ = _patient(client)
    token = client.get(f"{API}/patients/me/qr", headers=auth(ptok)).json()["access_url"].split("token=")[1]
    # a regular patient (not emergency role) cannot request emergency access
    r = client.post(f"{API}/emergency/request-access", headers=auth(ptok), json={"token": token, "reason": "testing access"})
    assert r.status_code == 403


def test_emergency_invalid_token(client):
    emtok = _emergency(client)
    r = client.post(f"{API}/emergency/request-access", headers=auth(emtok), json={"token": "not-a-real-token", "reason": "test"})
    assert r.status_code == 400
    # resolve invalid
    assert client.get(f"{API}/emergency/resolve", params={"token": "nope"}).status_code == 404


def test_emergency_revocation_and_qr_revocation(client):
    ptok, pid = _patient(client)
    token = client.get(f"{API}/patients/me/qr", headers=auth(ptok)).json()["access_url"].split("token=")[1]
    emtok = _emergency(client)
    sess = client.post(f"{API}/emergency/request-access", headers=auth(emtok), json={"token": token, "reason": "test access now"}).json()
    # profile works
    assert client.get(f"{API}/emergency/profile", params={"session_token": sess["session_token"]}).status_code == 200
    # patient revokes session
    session_id = client.get(f"{API}/emergency/sessions", headers=auth(ptok)).json()[0]["id"]
    client.post(f"{API}/emergency/revoke", headers=auth(ptok), params={"session_id": session_id})
    assert client.get(f"{API}/emergency/profile", params={"session_token": sess["session_token"]}).status_code == 401


def test_qr_regeneration_invalidates_old(client):
    ptok, _ = _patient(client)
    old = client.get(f"{API}/patients/me/qr", headers=auth(ptok)).json()["access_url"].split("token=")[1]
    new = client.post(f"{API}/patients/me/qr/regenerate", headers=auth(ptok)).json()["access_url"].split("token=")[1]
    assert old != new
    # old QR no longer resolves (protection against copied QR codes)
    assert client.get(f"{API}/emergency/resolve", params={"token": old}).status_code == 404
    assert client.get(f"{API}/emergency/resolve", params={"token": new}).status_code == 200


def test_expired_emergency_token_safe(client):
    # invalid/expired session token handled safely
    assert client.get(f"{API}/emergency/profile", params={"session_token": "bogus"}).status_code == 401
