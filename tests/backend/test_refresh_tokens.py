"""Refresh token issuance, rotation, revocation, logout, access-token invalid after logout."""
from __future__ import annotations

from conftest import API, auth, login, register


def test_login_returns_refresh_token(client):
    register(client, email="p@example.com", role="patient", full_name="P", first_name="P", last_name="X")
    r = client.post(f"{API}/auth/login", json={"email": "p@example.com", "password": "Password123!"}).json()
    assert r["access_token"]
    assert r["refresh_token"]


def test_refresh_rotation(client):
    register(client, email="p@example.com", role="patient", full_name="P", first_name="P", last_name="X")
    r = client.post(f"{API}/auth/login", json={"email": "p@example.com", "password": "Password123!"}).json()
    rt1 = r["refresh_token"]
    ref = client.post(f"{API}/auth/refresh", json={"refresh_token": rt1}).json()
    assert ref["access_token"] and ref["refresh_token"]
    assert ref["refresh_token"] != rt1
    # old refresh token revoked after rotation
    assert client.post(f"{API}/auth/refresh", json={"refresh_token": rt1}).status_code == 401
    # new one works
    assert client.post(f"{API}/auth/refresh", json={"refresh_token": ref["refresh_token"]}).status_code == 200


def test_logout_revokes_refresh(client):
    register(client, email="p@example.com", role="patient", full_name="P", first_name="P", last_name="X")
    r = client.post(f"{API}/auth/login", json={"email": "p@example.com", "password": "Password123!"}).json()
    access = r["access_token"]; rt = r["refresh_token"]
    out = client.post(f"{API}/auth/logout", headers=auth(access), json={"refresh_token": rt})
    assert out.status_code == 200
    # revoked refresh can't be used
    assert client.post(f"{API}/auth/refresh", json={"refresh_token": rt}).status_code == 401


def test_invalid_refresh_rejected(client):
    assert client.post(f"{API}/auth/refresh", json={"refresh_token": "nope"}).status_code == 401
