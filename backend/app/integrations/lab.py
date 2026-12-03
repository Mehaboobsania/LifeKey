"""Diagnostic laboratory integration interface + demonstration provider.

Extensible `LabProvider`. The demo provider returns SYNTHETIC records, clearly
labelled. Authorised real lab APIs plug in via config. No portal scraping.
"""
from __future__ import annotations

from dataclasses import dataclass

from app.core.config import settings


@dataclass
class LabRecord:
    test_name: str
    value: str
    unit: str
    result_date: str | None
    reference_range_text: str = ""
    flag: str = ""


class LabProvider:
    name = "abstract"

    def status(self) -> dict:
        raise NotImplementedError

    def fetch_results(self, patient_code: str) -> list[LabRecord]:
        raise NotImplementedError


class DemoLabProvider(LabProvider):
    name = "demo"

    def status(self) -> dict:
        return {"provider": "demo", "sandbox": True, "note": "Synthetic demonstration lab provider; not a real laboratory."}

    def fetch_results(self, patient_code: str) -> list[LabRecord]:
        # synthetic records only
        return [
            LabRecord("Haemoglobin", "13.2", "g/dL", None, "12-16", ""),
            LabRecord("Fasting Glucose", "98", "mg/dL", None, "70-100", ""),
            LabRecord("HbA1c", "5.6", "%", None, "<5.7", ""),
        ]


class CustomLabProvider(LabProvider):
    name = "custom"

    def status(self) -> dict:
        return {"provider": "custom", "configured": bool(settings.LAB_API_BASE_URL and settings.LAB_API_KEY),
                "base_url": settings.LAB_API_BASE_URL, "note": "Authorised lab API adapter; requires credentials."}

    def fetch_results(self, patient_code: str) -> list[LabRecord]:
        if not (settings.LAB_API_BASE_URL and settings.LAB_API_KEY):
            raise RuntimeError("Custom lab provider not configured (LAB_API_BASE_URL/LAB_API_KEY).")
        import httpx

        resp = httpx.get(settings.LAB_API_BASE_URL.rstrip("/") + f"/results/{patient_code}",
                         headers={"Authorization": f"Bearer {settings.LAB_API_KEY}"}, timeout=30.0)
        resp.raise_for_status()
        return [LabRecord(**r) for r in resp.json()]


def get_lab_provider() -> LabProvider:
    return CustomLabProvider() if settings.LAB_PROVIDER == "custom" else DemoLabProvider()
