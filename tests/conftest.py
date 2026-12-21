"""Test configuration. Isolated temp DB + storage per test. No real data."""
from __future__ import annotations

import os
import sys
import tempfile

# ---- env must be set BEFORE importing app ----
_TMP = tempfile.mkdtemp(prefix="lifekey-test-")
os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(_TMP, "test.db").replace("\\", "/")
os.environ["STORAGE_DIR"] = os.path.join(_TMP, "files")
os.environ["SECRET_KEY"] = "test-secret-key-not-for-production"
os.environ["AI_PROVIDER"] = "local"
os.environ["TRANSLATION_PROVIDER"] = "local_simulation"
os.environ["SPEECH_PROVIDER"] = "local_simulation"

BACKEND = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backend")
sys.path.insert(0, BACKEND)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.db import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402

API = "/api/v1"
DEMO_PASSWORD = "LifekeyDemo123!"


@pytest.fixture()
def db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db):
    # Isolate in-memory rate limiters between tests (emergency workflow tests make many requests).
    from app.api import deps

    for lim in (getattr(deps, "_rate_limiter", None), getattr(deps, "_emergency_limiter", None)):
        for obj in (lim, getattr(lim, "_fallback", None)):
            hits = getattr(obj, "_hits", None)
            lock = getattr(obj, "_lock", None)
            if hits is not None:
                if lock is not None:
                    with lock:
                        hits.clear()
                else:
                    hits.clear()
    with TestClient(app) as c:
        yield c


def register(client, *, email, password="Password123!", full_name="Test User", role="patient", **kw):
    body = {"email": email, "password": password, "full_name": full_name, "role": role, **kw}
    r = client.post(f"{API}/auth/register", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def login(client, email, password=DEMO_PASSWORD):
    r = client.post(f"{API}/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def auth(token):
    return {"Authorization": f"Bearer {token}"}
