"""Public emergency snapshot shown to anyone who scans the patient's QR.

The patient controls whether it is on (default on) and every view is audited.
It must stay narrower than the PIN/professional emergency profile and must never be
reachable with the printed patient code alone.
"""
from __future__ import annotations

from conftest import API, auth, login, register


def _patient(client, email="pat@example.com"):
    register(client, email=email, role="patient", full_name="Ananya Sharma", first_name="Ananya", last_name="Sharma")
    tok = login(client, email, "Password123!")
    assert client.put(f"{API}/patients/me", headers=auth(tok), json={
        "date_of_birth": "1985-04-12", "blood_group": "O+",
        "emergency_contact_name": "Rohan Sharma", "emergency_contact_phone": "+91-9111111111",
        "emergency_contact_relation": "Brother",
    }).status_code == 200
    assert client.post(f"{API}/allergies", headers=auth(tok), json={
        "allergen": "Penicillin", "reaction": "Rash", "severity": "high",
    }).status_code == 201
    assert client.post(f"{API}/medications", headers=auth(tok), json={
        "name": "Metformin", "dosage": "500 mg", "frequency": "twice daily", "status": "active",
    }).status_code == 201
    me = client.get(f"{API}/patients/me", headers=auth(tok)).json()
    qr = client.get(f"{API}/patients/me/qr", headers=auth(tok)).json()
    token = qr["access_url"].split("token=")[1]
    return tok, me["patient_code"], token


def test_public_snapshot_shows_basic_emergency_info_and_is_audited(client):
    tok, code, token = _patient(client)

    r = client.get(f"{API}/emergency/public-snapshot", params={"token": token})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["available"] is True and body["generated_at"]
    p = body["profile"]
    assert p["name"] == "Ananya Sharma" and p["patient_code"] == code
    assert p["blood_group"] == "O+"
    assert any(a["allergen"] == "Penicillin" for a in p["allergies"])
    assert any(m["name"] == "Metformin" for m in p["current_and_recent_medications"])
    assert any(c["name"] == "Rohan Sharma" for c in p["emergency_contacts"])
    assert any("Penicillin" in w for w in p["important_warnings"])
    # Narrower than the full emergency session profile.
    for excluded in ("recent_lab_results", "relevant_history", "upcoming_appointments"):
        assert excluded not in p
    for secret in ("stored_path", "ocr_text", "patient_code_hash"):
        assert secret not in r.text
    assert code not in token

    # Every view is recorded in the patient's audit history and access history.
    audit = client.get(f"{API}/audit", headers=auth(tok)).json()
    views = [e for e in audit if e["action"] == "emergency_public_snapshot_viewed"]
    assert len(views) == 1 and views[0]["metadata"]["scope"] == "public_snapshot"
    access = client.get(f"{API}/audit/access", headers=auth(tok)).json()
    assert any(e["action"] == "emergency_public_snapshot_viewed" for e in access)

    # Resolve still returns identity only, and now reports snapshot availability.
    res = client.get(f"{API}/emergency/resolve", params={"token": token}).json()
    assert res["resolved"] is True and res["public_snapshot_available"] is True
    assert "allerg" not in str(res).lower() and "Penicillin" not in str(res)


def test_public_snapshot_rejects_patient_code_and_revoked_qr(client):
    _tok, code, token = _patient(client)

    # The printed patient code is not secret; it must never unlock the snapshot.
    r = client.get(f"{API}/emergency/public-snapshot", params={"token": code})
    assert r.status_code == 404
    assert "Penicillin" not in r.text

    # Invalid QR is refused with no medical data.
    r = client.get(f"{API}/emergency/public-snapshot", params={"token": "not-a-real-token"})
    assert r.status_code == 404
    assert "Penicillin" not in r.text

    # Regenerating the QR invalidates the old token for the public snapshot too.
    new_token = client.post(f"{API}/patients/me/qr/regenerate", headers=auth(_tok)).json()["access_url"].split("token=")[1]
    assert client.get(f"{API}/emergency/public-snapshot", params={"token": token}).status_code == 404
    assert client.get(f"{API}/emergency/public-snapshot", params={"token": new_token}).status_code == 200


def test_patient_can_turn_public_snapshot_off_and_on(client):
    tok, _code, token = _patient(client)

    # Status/toggle require a signed-in patient.
    assert client.get(f"{API}/emergency/public-snapshot/status").status_code == 401
    assert client.post(f"{API}/emergency/public-snapshot", json={"enabled": False}).status_code == 401

    st = client.get(f"{API}/emergency/public-snapshot/status", headers=auth(tok)).json()
    assert st["enabled"] is True  # default on: scanning the QR helps a bystander

    r = client.post(f"{API}/emergency/public-snapshot", headers=auth(tok), json={"enabled": False})
    assert r.status_code == 200 and r.json()["enabled"] is False
    assert client.get(f"{API}/emergency/public-snapshot/status", headers=auth(tok)).json()["enabled"] is False

    r = client.get(f"{API}/emergency/public-snapshot", params={"token": token})
    assert r.status_code == 200
    assert r.json()["available"] is False
    assert "Penicillin" not in r.text and "Metformin" not in r.text

    res = client.get(f"{API}/emergency/resolve", params={"token": token}).json()
    assert res["public_snapshot_available"] is False

    audit = client.get(f"{API}/audit", headers=auth(tok)).json()
    assert any(e["action"] == "emergency_public_snapshot_disabled" for e in audit)
    # Turning it off never re-exposes medical data; turning it back on does.
    assert client.post(f"{API}/emergency/public-snapshot", headers=auth(tok), json={"enabled": True}).status_code == 200
    r = client.get(f"{API}/emergency/public-snapshot", params={"token": token})
    assert r.json()["available"] is True and "Penicillin" in r.text
    audit = client.get(f"{API}/audit", headers=auth(tok)).json()
    assert any(e["action"] == "emergency_public_snapshot_enabled" for e in audit)
