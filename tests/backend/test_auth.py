"""Registration, login, authentication, RBAC."""
from __future__ import annotations

from conftest import API, auth, login, register


def test_registration_creates_patient(client):
    u = register(client, email="new@example.com", full_name="New Patient", role="patient", first_name="New", last_name="Patient")
    assert u["role"] == "patient"
    token = login(client, "new@example.com", "Password123!")
    me = client.get(f"{API}/auth/me", headers=auth(token)).json()
    assert me["email"] == "new@example.com"
    # patient profile created
    p = client.get(f"{API}/patients/me", headers=auth(token)).json()
    assert p["patient_code"].startswith("LK-")


def test_registration_all_roles(client):
    for i, role in enumerate(["patient", "doctor", "family_member", "caregiver", "emergency_medical", "administrator"]):
        u = register(client, email=f"role{i}@example.com", role=role, full_name=f"User {i}")
        assert u["role"] == role


def test_invalid_role_rejected(client):
    r = client.post(f"{API}/auth/register", json={"email": "x@example.com", "password": "Password123!", "full_name": "X", "role": "superuser"})
    assert r.status_code == 422


def test_weak_password_rejected(client):
    r = client.post(f"{API}/auth/register", json={"email": "x@example.com", "password": "short", "full_name": "X"})
    assert r.status_code == 422


def test_login_wrong_password(client):
    register(client, email="a@example.com")
    r = client.post(f"{API}/auth/login", json={"email": "a@example.com", "password": "wrong-password"})
    assert r.status_code == 401


def test_protected_endpoint_requires_token(client):
    assert client.get(f"{API}/patients/me").status_code == 401
    assert client.get(f"{API}/patients/me", headers={"Authorization": "Bearer bad"}).status_code == 401


def test_password_not_returned(client):
    register(client, email="secret@example.com")
    token = login(client, "secret@example.com", "Password123!")
    body = client.get(f"{API}/auth/me", headers=auth(token)).json()
    assert "hashed_password" not in body and "password" not in body


def test_rbac_admin_not_automatic_medical_access(client):
    # seed a patient + admin
    register(client, email="pat@example.com", role="patient", full_name="Pat", first_name="Pat", last_name="X")
    ptok = login(client, "pat@example.com", "Password123!")
    pid = client.get(f"{API}/patients/me", headers=auth(ptok)).json()["id"]
    register(client, email="adm@example.com", role="administrator", full_name="Admin")
    atok = login(client, "adm@example.com", "Password123!")
    # admin has no consent -> cannot read patient timeline
    r = client.get(f"{API}/timeline", params={"patient_id": pid}, headers=auth(atok))
    assert r.status_code == 403
    # admin can access admin endpoints
    assert client.get(f"{API}/admin/users", headers=auth(atok)).status_code == 200
    # non-admin cannot access admin endpoints
    assert client.get(f"{API}/admin/users", headers=auth(ptok)).status_code == 403


def test_resource_level_access(client):
    register(client, email="p1@example.com", role="patient", full_name="P1", first_name="P1", last_name="A")
    t1 = login(client, "p1@example.com", "Password123!")
    pid1 = client.get(f"{API}/patients/me", headers=auth(t1)).json()["id"]
    register(client, email="p2@example.com", role="patient", full_name="P2", first_name="P2", last_name="B")
    t2 = login(client, "p2@example.com", "Password123!")
    # p2 cannot read p1 timeline
    r = client.get(f"{API}/timeline", params={"patient_id": pid1}, headers=auth(t2))
    assert r.status_code == 403
