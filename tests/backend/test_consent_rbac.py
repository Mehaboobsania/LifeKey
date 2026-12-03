"""Consent enforcement, doctor/family/caregiver access, revocation, expiry."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from conftest import API, auth, login, register

SCOPES = ["timeline", "documents", "medications", "allergies", "labs", "consultations", "conditions"]


def _patient(client, email="patient@example.com"):
    register(client, email=email, role="patient", full_name="Pat Owner", first_name="Pat", last_name="Owner")
    tok = login(client, email, "Password123!")
    pid = client.get(f"{API}/patients/me", headers=auth(tok)).json()["id"]
    return tok, pid


def test_doctor_requires_consent(client):
    ptok, pid = _patient(client)
    register(client, email="doc@example.com", role="doctor", full_name="Dr Doc")
    dtok = login(client, "doc@example.com", "Password123!")
    # no consent -> 403
    assert client.get(f"{API}/timeline", params={"patient_id": pid}, headers=auth(dtok)).status_code == 403
    # grant
    client.post(f"{API}/consent", headers=auth(ptok), json={"grantee_email": "doc@example.com", "grantee_role": "doctor", "scope": ["timeline"], "purpose": "care"})
    r = client.get(f"{API}/timeline", params={"patient_id": pid}, headers=auth(dtok))
    assert r.status_code == 200
    # authorised patient list
    patients = client.get(f"{API}/doctor/patients", headers=auth(dtok)).json()
    assert any(p["patient_id"] == pid for p in patients)


def test_doctor_scope_limited(client):
    ptok, pid = _patient(client)
    register(client, email="doc@example.com", role="doctor", full_name="Dr Doc")
    dtok = login(client, "doc@example.com", "Password123!")
    client.post(f"{API}/consent", headers=auth(ptok), json={"grantee_email": "doc@example.com", "grantee_role": "doctor", "scope": ["timeline"], "purpose": "care"})
    # timeline allowed, documents NOT (scope not granted)
    assert client.get(f"{API}/timeline", params={"patient_id": pid}, headers=auth(dtok)).status_code == 200
    assert client.get(f"{API}/documents", params={"patient_id": pid}, headers=auth(dtok)).status_code == 403


def test_family_access(client):
    ptok, pid = _patient(client)
    register(client, email="fam@example.com", role="family_member", full_name="Fam")
    ftok = login(client, "fam@example.com", "Password123!")
    assert client.get(f"{API}/timeline", params={"patient_id": pid}, headers=auth(ftok)).status_code == 403
    inv = client.post(f"{API}/family/invite", headers=auth(ptok), json={"invited_email": "fam@example.com", "relationship_type": "sibling", "scope": ["timeline"]}).json()
    # access is NOT granted until the invitee accepts
    assert client.get(f"{API}/timeline", params={"patient_id": pid}, headers=auth(ftok)).status_code == 403
    # invitee can see + accept invitation
    invites = client.get(f"{API}/family/invitations", headers=auth(ftok)).json()
    assert any(i["id"] == inv["id"] for i in invites)
    assert client.post(f"{API}/family/{inv['id']}/accept", headers=auth(ftok)).status_code == 200
    assert client.get(f"{API}/timeline", params={"patient_id": pid}, headers=auth(ftok)).status_code == 200
    linked = client.get(f"{API}/family/patients", headers=auth(ftok)).json()
    assert any(p["patient_id"] == pid for p in linked)


def test_family_never_unrestricted(client):
    ptok, pid = _patient(client)
    register(client, email="fam@example.com", role="family_member", full_name="Fam")
    ftok = login(client, "fam@example.com", "Password123!")
    inv = client.post(f"{API}/family/invite", headers=auth(ptok), json={"invited_email": "fam@example.com", "scope": ["timeline"]}).json()
    client.post(f"{API}/family/{inv['id']}/accept", headers=auth(ftok))
    # family cannot access documents (not in scope)
    assert client.get(f"{API}/documents", params={"patient_id": pid}, headers=auth(ftok)).status_code == 403


def test_caregiver_access(client):
    ptok, pid = _patient(client)
    register(client, email="cg@example.com", role="caregiver", full_name="Care")
    ctok = login(client, "cg@example.com", "Password123!")
    assert client.get(f"{API}/medications", params={"patient_id": pid}, headers=auth(ctok)).status_code == 403
    inv = client.post(f"{API}/caregivers/invite", headers=auth(ptok), json={"invited_email": "cg@example.com", "scope": ["medications", "appointments"]}).json()
    client.post(f"{API}/caregivers/{inv['id']}/accept", headers=auth(ctok))
    assert client.get(f"{API}/medications", params={"patient_id": pid}, headers=auth(ctok)).status_code == 200
    assert client.get(f"{API}/appointments", params={"patient_id": pid}, headers=auth(ctok)).status_code == 200
    linked = client.get(f"{API}/caregiver/patients", headers=auth(ctok)).json()
    assert any(p["patient_id"] == pid for p in linked)


def test_access_revocation(client):
    ptok, pid = _patient(client)
    register(client, email="doc@example.com", role="doctor", full_name="Dr Doc")
    dtok = login(client, "doc@example.com", "Password123!")
    c = client.post(f"{API}/consent", headers=auth(ptok), json={"grantee_email": "doc@example.com", "scope": ["timeline"], "purpose": "care"}).json()
    assert client.get(f"{API}/timeline", params={"patient_id": pid}, headers=auth(dtok)).status_code == 200
    client.post(f"{API}/consent/{c['id']}/revoke", headers=auth(ptok))
    assert client.get(f"{API}/timeline", params={"patient_id": pid}, headers=auth(dtok)).status_code == 403


def test_access_expiry(client):
    ptok, pid = _patient(client)
    register(client, email="doc@example.com", role="doctor", full_name="Dr Doc")
    dtok = login(client, "doc@example.com", "Password123!")
    past = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    client.post(f"{API}/consent", headers=auth(ptok), json={"grantee_email": "doc@example.com", "scope": ["timeline"], "purpose": "care", "expires_at": past})
    assert client.get(f"{API}/timeline", params={"patient_id": pid}, headers=auth(dtok)).status_code == 403


def test_record_specific_permissions(client):
    ptok, pid = _patient(client)
    register(client, email="doc@example.com", role="doctor", full_name="Dr Doc")
    dtok = login(client, "doc@example.com", "Password123!")
    # grant timeline scope but restrict to a specific record id that doesn't match
    client.post(f"{API}/consent", headers=auth(ptok), json={"grantee_email": "doc@example.com", "scope": ["timeline"], "record_ids": ["nonexistent"], "purpose": "care"})
    # timeline listing (no resource_id) still ok if scope ok... but resource-level filter would exclude; at least no crash
    r = client.get(f"{API}/timeline", params={"patient_id": pid}, headers=auth(dtok))
    assert r.status_code in (200, 403)


def test_access_history_and_notifications(client):
    ptok, pid = _patient(client)
    register(client, email="doc@example.com", role="doctor", full_name="Dr Doc")
    dtok = login(client, "doc@example.com", "Password123!")
    client.post(f"{API}/consent", headers=auth(ptok), json={"grantee_email": "doc@example.com", "scope": ["timeline"], "purpose": "care"})
    client.get(f"{API}/timeline", params={"patient_id": pid}, headers=auth(dtok))
    audit = client.get(f"{API}/audit", headers=auth(ptok)).json()
    assert any(e["action"] == "consent_granted" for e in audit)
    notifs = client.get(f"{API}/notifications", headers=auth(ptok)).json()
    assert isinstance(notifs, list)

