"""Production real-world registration restrictions."""
from __future__ import annotations

from conftest import API, register

from app.core.config import settings


def test_production_admin_self_register_blocked(client, monkeypatch):
    monkeypatch.setattr(settings, "APP_ENV", "production")
    r = client.post(f"{API}/auth/register", json={"email": "x@example.com", "password": "Password123!", "full_name": "X", "role": "administrator", "agree_terms": True})
    assert r.status_code == 400
    assert "administrator" in r.json()["detail"].lower() or "cannot" in r.json()["detail"].lower()


def test_production_doctor_pending_approval(client, monkeypatch):
    monkeypatch.setattr(settings, "APP_ENV", "production")
    r = client.post(f"{API}/auth/register", json={"email": "d@example.com", "password": "Password123!", "full_name": "D", "role": "doctor", "agree_terms": True})
    assert r.status_code == 201
    # inactive until verified by an admin; cannot log in yet
    login = client.post(f"{API}/auth/login", json={"email": "d@example.com", "password": "Password123!"})
    assert login.status_code == 401


def test_production_patient_active(client, monkeypatch):
    monkeypatch.setattr(settings, "APP_ENV", "production")
    r = client.post(f"{API}/auth/register", json={"email": "p@example.com", "password": "Password123!", "full_name": "P", "role": "patient", "agree_terms": True})
    assert r.status_code == 201
    assert client.post(f"{API}/auth/login", json={"email": "p@example.com", "password": "Password123!"}).status_code == 200

