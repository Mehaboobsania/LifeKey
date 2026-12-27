"""Phone-reachable QR links + honest capability statuses (no external services)."""
from __future__ import annotations

from conftest import API, auth, login, register

from app.core.config import settings


def _patient(client, email="qrpat@example.com"):
    register(client, email=email, role="patient", full_name="QR Pat", first_name="QR", last_name="Pat")
    return login(client, email, "Password123!")


def test_qr_payload_and_png_prefer_configured_public_base(client, monkeypatch):
    monkeypatch.setattr(settings, "PUBLIC_BASE_URL", "http://192.168.50.10:3000/")
    tok = _patient(client)

    qr = client.get(f"{API}/patients/me/qr", headers=auth(tok)).json()
    assert qr["access_url"].startswith("/emergency?token=")
    assert qr["qr_base_url"] == "http://192.168.50.10:3000"
    assert qr["qr_url"] == f"http://192.168.50.10:3000{qr['access_url']}"
    assert "Pat" not in qr["qr_url"]  # QR still contains only the identifier URL

    ident = client.get(f"{API}/patients/me/identity", headers=auth(tok)).json()
    assert ident["emergency_qr"]["qr_url"].startswith("http://192.168.50.10:3000/emergency?token=")
    assert ident["qr_base_urls"][0] == "http://192.168.50.10:3000"

    png = client.get(f"{API}/patients/me/qr.png", headers=auth(tok))
    assert png.status_code == 200
    assert png.headers["content-type"] == "image/png"
    assert png.content[:8] == b"\x89PNG\r\n\x1a\n"


def test_qr_uses_lan_address_when_no_public_url_and_origin_is_loopback(client, monkeypatch):
    from app.core import urls

    monkeypatch.setattr(settings, "PUBLIC_BASE_URL", "")
    monkeypatch.setattr(settings, "FRONTEND_URL", "http://localhost:3000")
    monkeypatch.setattr(urls, "lan_ipv4_addresses", lambda: ["192.168.1.77"])
    # Simulate a request that arrived via localhost (so it cannot be used in a QR).
    monkeypatch.setattr(urls, "request_origin", lambda request=None: "http://localhost:3000")
    tok = _patient(client, email="qrlan@example.com")
    qr = client.get(f"{API}/patients/me/qr", headers=auth(tok)).json()
    assert qr["qr_base_url"] == "http://192.168.1.77:3000"
    assert qr["qr_url"] == f"http://192.168.1.77:3000{qr['access_url']}"
    status = urls.public_url_status(None)
    assert status["phone_reachable"] is True
    assert status["base_url"] == "http://192.168.1.77:3000"
    assert status["reachable_via"] == "LAN address"
    assert "192.168.1.77:3000" in status["detail"]


def test_public_url_status_honest_when_loopback_only(monkeypatch):
    from app.core import urls

    monkeypatch.setattr(settings, "PUBLIC_BASE_URL", "")
    monkeypatch.setattr(settings, "FRONTEND_URL", "http://localhost:3000")
    monkeypatch.setattr(urls, "lan_ipv4_addresses", lambda: [])
    monkeypatch.setattr(urls, "request_origin", lambda request=None: "http://localhost:3000")
    status = urls.public_url_status(None)
    assert status["phone_reachable"] is False
    assert status["status"] == "unavailable"
    assert status["reachable_via"] == "loopback only"
    assert status["remediation"]


def test_public_url_status_configured(monkeypatch):
    from app.core import urls

    monkeypatch.setattr(settings, "PUBLIC_BASE_URL", "https://demo-tunnel.example/")
    monkeypatch.setattr(urls, "lan_ipv4_addresses", lambda: ["192.168.1.77"])
    status = urls.public_url_status(None)
    assert status["base_url"] == "https://demo-tunnel.example"
    assert status["reachable_via"] == "PUBLIC_BASE_URL"
    assert status["phone_reachable"] is True


def test_capabilities_reports_public_url_and_ai_generative(client, monkeypatch):
    from app.services import capabilities as caps

    monkeypatch.setattr(settings, "PUBLIC_BASE_URL", "http://192.168.50.10:3000")
    monkeypatch.setattr(settings, "AI_PROVIDER", "local_llm")
    monkeypatch.setattr(settings, "LOCAL_LLM_BASE_URL", "http://127.0.0.1:11434/v1")
    monkeypatch.setattr(settings, "LOCAL_LLM_MODEL", "llama3:latest")

    monkeypatch.setattr(caps, "_local_llm_reachable", lambda base: False)
    body = client.get(f"{API}/system/capabilities").json()
    assert body["public_url"]["status"] == "real_local"
    assert body["public_url"]["base_url"] == "http://192.168.50.10:3000"
    assert body["public_url"]["phone_reachable"] is True
    assert body["ai"]["status"] == "unavailable"
    assert body["ai"]["provider"] == "local_llm"
    assert body["ai"]["reachable"] is False
    assert "fall back" in body["ai"]["detail"].lower()
    assert body["ai"]["remediation"]

    monkeypatch.setattr(caps, "_local_llm_reachable", lambda base: True)
    body = client.get(f"{API}/system/capabilities").json()
    assert body["ai"]["status"] == "real_local"
    assert body["ai"]["provider"] == "local_llm"
    assert body["ai"]["generative"] is True
    assert body["ai"]["reachable"] is True
    assert body["ai"]["model"] == "llama3:latest"


def test_capabilities_storage_encryption_honest(client, monkeypatch):
    from cryptography.fernet import Fernet

    monkeypatch.setattr(settings, "STORAGE_ENCRYPTION_KEY", "not-a-valid-fernet-key")
    body = client.get(f"{API}/system/capabilities").json()
    assert body["storage"]["status"] == "unavailable"
    assert body["storage"]["at_rest_encryption"] is False
    assert body["storage"]["encryption_key_valid"] is False
    assert "not a valid Fernet key" in body["storage"]["detail"]

    monkeypatch.setattr(settings, "STORAGE_ENCRYPTION_KEY", Fernet.generate_key().decode())
    body = client.get(f"{API}/system/capabilities").json()
    assert body["storage"]["status"] == "real_local"
    assert body["storage"]["at_rest_encryption"] is True
    assert body["storage"]["encryption_key_valid"] is True
    assert "encrypted at rest" in body["storage"]["detail"]


def test_capabilities_abdm_and_lab_never_claim_configured_when_incomplete(client, monkeypatch):
    from app.services import capabilities as caps

    class _Abdm:
        name = "abdm_sandbox"

        def status(self):
            return {"configured": False}

    class _Lab:
        name = "custom"

        def status(self):
            return {"configured": False}

    monkeypatch.setattr(caps, "get_abdm_provider", lambda: _Abdm())
    monkeypatch.setattr(caps, "get_lab_provider", lambda: _Lab())
    body = client.get(f"{API}/system/capabilities").json()
    assert body["abdm"]["status"] == "unavailable"
    assert body["abdm"]["status"] != "configured"
    assert "missing" in body["abdm"]["detail"].lower()
    assert body["laboratory"]["status"] == "unavailable"
    assert body["laboratory"]["status"] != "configured"
    assert "LAB_API_BASE_URL" in body["laboratory"]["detail"]
