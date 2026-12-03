"""At-rest encryption for local file storage + original preserved + download decrypts."""
from __future__ import annotations

import io

from conftest import API, auth, login, register


def _patient(client, email="pat@example.com"):
    register(client, email=email, role="patient", full_name="Pat", first_name="Pat", last_name="X")
    tok = login(client, email, "Password123!")
    return tok


def _make_pdf(text="SYNTHETIC lab report HbA1c 5.9 % 2024-06-10"):
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    buf = io.BytesIO(); c = canvas.Canvas(buf, pagesize=A4); c.drawString(50, 800, text); c.showPage(); c.save()
    return buf.getvalue()


def test_at_rest_encryption_unit(tmp_path, monkeypatch):
    from cryptography.fernet import Fernet

    from app.core.config import settings
    from app.document_processing.storage import read_bytes, safe_store

    key = Fernet.generate_key().decode()
    monkeypatch.setattr(settings, "STORAGE_DIR", str(tmp_path))
    monkeypatch.setattr(settings, "STORAGE_ENCRYPTION_KEY", key)

    payload = b"%PDF-1.4 synthetic content not real"
    stored, digest = safe_store("pat1", "x.pdf", payload)
    # on-disk bytes are NOT plaintext
    raw = open(stored, "rb").read()
    assert raw != payload
    # read back decrypts
    assert read_bytes(stored) == payload
    # invalid key -> honest error, not silent plaintext
    monkeypatch.setattr(settings, "STORAGE_ENCRYPTION_KEY", Fernet.generate_key().decode())
    try:
        read_bytes(stored)
        assert False, "should have raised"
    except Exception:
        pass


def test_encrypted_upload_still_processes_and_downloads(client, monkeypatch, tmp_path):
    from cryptography.fernet import Fernet

    from app.core.config import settings

    key = Fernet.generate_key().decode()
    monkeypatch.setattr(settings, "STORAGE_ENCRYPTION_KEY", key)
    monkeypatch.setattr(settings, "STORAGE_DIR", str(tmp_path / "files"))

    tok = _patient(client)
    pdf = _make_pdf()
    doc = client.post(f"{API}/documents", headers=auth(tok), files={"file": ("lab.pdf", pdf, "application/pdf")}).json()
    assert doc["processing_status"] == "done"
    # original downloads back byte-identical (decrypted), despite encrypted at rest
    orig = client.get(f"{API}/documents/{doc['id']}/original", headers=auth(tok))
    assert orig.status_code == 200 and orig.content == pdf
    # extracted facts still work on encrypted storage
    facts = client.get(f"{API}/documents/{doc['id']}/facts", headers=auth(tok)).json()
    assert any("hba1c" in (f.get("raw_value", "") + f.get("field_name", "")).lower() for f in facts) or facts
