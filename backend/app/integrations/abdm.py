"""ABDM / ABHA (Ayushman Bharat Digital Mission) integration adapter.

ARCHITECTURE + SANDBOX MOCK. We do NOT claim real ABDM connectivity.

ABDMProvider interface:
  - discover_records(...)  : consent-based record discovery
  - request_consent(...)   : create consent request
  - fetch_records(...)     : fetch FHIR-compatible records on granted consent

Providers:
  - "sandbox_mock" (default): synthetic provider, clearly labelled, no network.
  - "abdm_sandbox"/"abdm_production": configured via env; requires real
    ABDM_CLIENT_ID/SECRET + network; raises honest error if not configured.

All exchanged records are FHIR-compatible (see integrations/fhir.py).
"""
from __future__ import annotations

from dataclasses import dataclass

from app.core.config import settings


@dataclass
class ABDMConsentRequest:
    patient_abha_id: str
    purpose: str
    hi_types: list[str]
    date_from: str | None
    date_to: str | None


@dataclass
class ABDMRecord:
    hi_type: str
    fhir_resource: dict
    source: str


class ABDMProvider:
    name = "abstract"

    def status(self) -> dict:
        raise NotImplementedError

    def discover_records(self, abha_id: str, purpose: str) -> list[dict]:
        raise NotImplementedError

    def request_consent(self, req: ABDMConsentRequest) -> dict:
        raise NotImplementedError

    def fetch_records(self, consent_id: str) -> list[ABDMRecord]:
        raise NotImplementedError


class SandboxMockABDMProvider(ABDMProvider):
    """Clearly-labelled synthetic provider. No real ABDM connectivity."""

    name = "sandbox_mock"

    def status(self) -> dict:
        return {
            "provider": self.name,
            "sandbox": True,
            "configured": False,
            "note": "Synthetic sandbox mock. NOT connected to real ABDM. No real patient data.",
            "supported_hi_types": ["Prescription", "DiagnosticReport", "DischargeSummary", "OPConsultation", "ImmunizationRecord", "LabReport"],
        }

    def discover_records(self, abha_id: str, purpose: str) -> list[dict]:
        return [{
            "hip_id": "sbx-synthetic-hip",
            "hip_name": "Synthetic Hospital (Sandbox)",
            "care_context_reference": "synth-ctx-0001",
            "hi_types": ["OPConsultation", "LabReport"],
            "note": "Synthetic discovery result; not real ABDM.",
        }]

    def request_consent(self, req: ABDMConsentRequest) -> dict:
        return {
            "consent_id": "synth-consent-" + (req.patient_abha_id or "anon"),
            "status": "GRANTED",  # synthetic sandbox
            "purpose": req.purpose,
            "hi_types": req.hi_types,
            "note": "Synthetic sandbox consent; not a real ABDM consent artifact.",
        }

    def fetch_records(self, consent_id: str) -> list[ABDMRecord]:
        # synthetic FHIR records
        return [
            ABDMRecord(
                hi_type="OPConsultation",
                source="ABDM sandbox mock",
                fhir_resource={
                    "resourceType": "Encounter", "status": "finished", "class": {"code": "AMB"},
                    "subject": {"display": "Synthetic Patient"},
                    "note": "Synthetic sandbox record; not real clinical data.",
                },
            ),
        ]


class RealABDMProvider(ABDMProvider):
    """Configured real ABDM adapter (HIU-style). Requires NHA registration + credentials + live env.

    HONEST: implemented to call ABDM gateway HTTP APIs, but NOT verified against a live
    sandbox in this build; `configured` only means credentials are present, NOT that
    connectivity works. NOT default. Real ABDM also requires callback webhooks,
    consent artifacts, and FHIR data encryption (keyMaterial) which MUST be validated
    against NHA ABDM docs + your HIU/HIP setup before any production use.
    """

    name = "abdm"

    def _require_config(self) -> None:
        missing = []
        if not settings.ABDM_CLIENT_ID:
            missing.append("ABDM_CLIENT_ID")
        if not settings.ABDM_CLIENT_SECRET:
            missing.append("ABDM_CLIENT_SECRET")
        if not settings.ABDM_BASE_URL:
            missing.append("ABDM_BASE_URL")
        if missing:
            raise RuntimeError(f"ABDM not configured: set {', '.join(missing)}. Real connectivity not claimed.")

    def _headers(self, token: str | None = None) -> dict:
        h = {"Content-Type": "application/json", "X-CM-ID": settings.ABDM_CM_ID}
        if token:
            h["Authorization"] = f"Bearer {token}"
        return h

    def _session_token(self) -> str:
        """ABDM gateway session. POST /gateway/v1/sessions {clientId, clientSecret}."""
        import httpx

        self._require_config()
        url = settings.ABDM_BASE_URL.rstrip("/") + "/gateway/v1/sessions"
        resp = httpx.post(url, headers=self._headers(),
                          json={"clientId": settings.ABDM_CLIENT_ID, "clientSecret": settings.ABDM_CLIENT_SECRET},
                          timeout=30.0)
        resp.raise_for_status()
        data = resp.json()
        token = data.get("accessToken") or data.get("access_token")
        if not token:
            raise RuntimeError(f"ABDM session did not return accessToken. Response keys: {list(data.keys())}")
        return token

    def status(self) -> dict:
        configured = bool(settings.ABDM_CLIENT_ID and settings.ABDM_CLIENT_SECRET and settings.ABDM_BASE_URL)
        return {"provider": self.name, "sandbox": settings.ABDM_PROVIDER == "abdm_sandbox",
                "configured": configured, "base_url": settings.ABDM_BASE_URL, "cm_id": settings.ABDM_CM_ID,
                "hip_id": settings.ABDM_HIP_ID,
                "verified": False,
                "note": "Real ABDM adapter with HTTP wiring; NOT verified in this build. Requires NHA registration, "
                        "credentials, live env, callbacks, consent artifacts, FHIR encryption. 'configured' != 'working'."}

    def discover_records(self, abha_id: str, purpose: str) -> list[dict]:
        """ABDM care-context discovery. Requires live env + callback URLs on a full HIU."""
        import httpx

        token = self._session_token()
        # v0.5 care-context discovery request (callback-driven in real ABDM; here best-effort sync)
        url = settings.ABDM_BASE_URL.rstrip("/") + "/v0.5/care-contexts/discover"
        payload = {"requestId": _rid(), "timestamp": _ts(),
                   "patient": {"id": abha_id}, "purpose": {"code": purpose or "CAREMGT", "text": purpose or "Clinical care"}}
        try:
            resp = httpx.post(url, headers=self._headers(token), json=payload, timeout=30.0)
            resp.raise_for_status()
            data = resp.json()
            results = data.get("careContexts") or data.get("careContexts", []) or data.get("data") or []
            return results if isinstance(results, list) else [data]
        except httpx.HTTPError as exc:
            raise RuntimeError(f"ABDM discovery request failed against live gateway: {exc}. "
                               "Full ABDM discovery is callback-driven; verify callbacks + sandbox access.") from exc

    def request_consent(self, req: ABDMConsentRequest) -> dict:
        """ABDM consent request. Real ABDM returns an id + async consent artifact via callback."""
        import httpx

        token = self._session_token()
        url = settings.ABDM_BASE_URL.rstrip("/") + "/v0.5/consent-requests"
        payload = {
            "requestId": _rid(), "timestamp": _ts(),
            "consent": {
                "purpose": {"code": req.purpose or "CAREMGT", "text": req.purpose or "Clinical care"},
                "patient": {"id": req.patient_abha_id},
                "hiu": {"id": settings.ABDM_HIP_ID or settings.ABDM_CLIENT_ID},
                "requester": {"name": "LIFEKEY", "identifier": {"value": settings.ABDM_HIP_ID or settings.ABDM_CLIENT_ID}},
                "hiTypes": req.hi_types, "permission": {"accessMode": "VIEW", "dateRange": {"from": req.date_from, "to": req.date_to},
                                                        "dataEraseAt": req.date_to, "frequency": {"unit": "HOUR", "value": 1, "repeats": 0}},
            },
        }
        try:
            resp = httpx.post(url, headers=self._headers(token), json=payload, timeout=30.0)
            resp.raise_for_status()
            data = resp.json()
            return {"status": "REQUESTED", "provider": "abdm", "raw": data,
                    "note": "Real ABDM consent is ASYNC: grant arrives via consent callback webhook. Verify against live sandbox."}
        except httpx.HTTPError as exc:
            raise RuntimeError(f"ABDM consent request failed against live gateway: {exc}. Verify callbacks + sandbox access.") from exc

    def fetch_records(self, consent_id: str) -> list[ABDMRecord]:
        """ABDM health-information fetch. Requires granted consent artifact + callback receiver + FHIR decryption."""
        import httpx

        token = self._session_token()
        url = settings.ABDM_BASE_URL.rstrip("/") + "/v0.5/health-information/cm/request"
        payload = {"requestId": _rid(), "timestamp": _ts(),
                   "hiRequest": {"consent": {"id": consent_id}, "dataPushUrl": "", "dateRange": {"from": None, "to": None},
                                 "keyMaterial": {"cryptoAlg": "ECDH", "curve": "Curve25519", "dhPublicKey": {"keyValue": ""}, "nonce": ""}}}
        try:
            resp = httpx.post(url, headers=self._headers(token), json=payload, timeout=30.0)
            resp.raise_for_status()
            raise RuntimeError(
                "ABDM health-information retrieval is callback-driven + encrypted. Request accepted at gateway, but "
                "records are delivered to your dataPushUrl callback as encrypted FHIR bundles. Implement callback receiver "
                "+ keyMaterial decryption + verify consent artifact before using. Not claiming retrieval succeeded.")
        except httpx.HTTPError as exc:
            raise RuntimeError(f"ABDM health-information request failed against live gateway: {exc}.") from exc


def _rid() -> str:
    import uuid

    return uuid.uuid4().hex


def _ts() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat()


def get_abdm_provider() -> ABDMProvider:
    if settings.ABDM_PROVIDER == "sandbox_mock":
        return SandboxMockABDMProvider()
    return RealABDMProvider()
