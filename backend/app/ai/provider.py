"""Configurable AI provider abstraction.

Supported providers (AI_PROVIDER):
  - "local"      : deterministic local fallback (no external API, no fabrication)
  - "openai"     : OpenAI-compatible API (OPENAI_API_KEY, OPENAI_BASE_URL, OPENAI_MODEL)
                   also covers local models exposed via an OpenAI-compatible server
                   (set AI_PROVIDER=local + LOCAL_LLM_BASE_URL, e.g. Ollama) -> see `local_llm`
  - "anthropic"  : Anthropic API (ANTHROPIC_API_KEY, ANTHROPIC_MODEL)

NO medical diagnosis or prescribing. Answers are grounded in retrieved evidence.
"""
from __future__ import annotations

import gc
import json
import os
from dataclasses import dataclass
from urllib.parse import urlparse

from app.core.config import settings


@dataclass
class LLMResult:
    text: str
    provider: str
    grounded: bool = True


SYSTEM_PROMPT = (
    "You are LIFEKEY's medical-memory assistant. You answer ONLY using the provided "
    "evidence from the patient's authorised medical records. You must:\n"
    "- Never fabricate records, dates, medications, dosages, or findings.\n"
    "- Cite sources (document, page, date, verification status) for each claim.\n"
    "- Distinguish patient-reported vs provider-verified vs AI-inferred facts.\n"
    "- Say clearly when information is not documented. 'Not documented' is NOT the same as 'does not exist'.\n"
    "- Never diagnose conditions, never prescribe or change medication, never give treatment advice.\n"
    "- If evidence is insufficient, say so. Encourage discussing questions with a clinician.\n"
    "You are not a doctor."
)


def provider_name() -> str:
    p = settings.AI_PROVIDER.lower()
    if p == "openai" and not settings.OPENAI_API_KEY:
        return "local"
    if p == "anthropic" and not settings.ANTHROPIC_API_KEY:
        return "local"
    if p in ("local_llm",) and not settings.LOCAL_LLM_BASE_URL:
        return "local"
    return p


def _local_llm_is_local() -> bool:
    host = (urlparse(settings.LOCAL_LLM_BASE_URL).hostname or "").lower()
    return host in {"127.0.0.1", "localhost", "::1"}


def available_memory_mb() -> int | None:
    """Best-effort available physical+commit memory in MiB (None if unknown)."""
    try:
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes

            class _MemoryStatusEx(ctypes.Structure):
                _fields_ = [
                    ("dwLength", wintypes.DWORD),
                    ("dwMemoryLoad", wintypes.DWORD),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            status = _MemoryStatusEx()
            status.dwLength = ctypes.sizeof(status)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                # A large allocation needs both physical RAM and commit charge.
                return int(min(status.ullAvailPhys, status.ullAvailPageFile) // (1024 * 1024))
        else:
            with open("/proc/meminfo", encoding="ascii") as fh:
                for line in fh:
                    if line.startswith("MemAvailable:"):
                        return int(line.split()[1]) // 1024
    except Exception:
        return None
    return None


def release_local_llm() -> bool:
    """Ask a local Ollama server to unload its model immediately (keep_alive=0).

    Only acts on loopback Ollama endpoints so cloud/custom OpenAI-compatible
    servers are never poked. Returns True if the unload request succeeded.
    """
    if settings.AI_PROVIDER.strip().lower() != "local_llm" or not settings.LOCAL_LLM_BASE_URL:
        return False
    if not _local_llm_is_local():
        return False
    base = settings.LOCAL_LLM_BASE_URL.rstrip("/")
    root = base[:-3] if base.endswith("/v1") else base
    try:
        import httpx

        resp = httpx.post(
            root + "/api/generate",
            json={"model": settings.LOCAL_LLM_MODEL, "keep_alive": 0},
            timeout=10.0,
        )
        if resp.status_code == 200:
            gc.collect()
            return True
    except Exception:
        pass
    return False


def ensure_local_llm_memory(required_mb: int) -> bool:
    """Free RAM for NLLB/Whisper by unloading a loopback Ollama model when low."""
    if settings.AI_PROVIDER.strip().lower() != "local_llm":
        return False
    available = available_memory_mb()
    if available is not None and available >= required_mb:
        return False
    return release_local_llm()


def release_other_local_models() -> None:
    """Drop cached NLLB/Whisper models so a local LLM can load on 16 GB hosts."""
    try:
        from app.speech.translation import release_nllb

        release_nllb()
    except Exception:
        pass
    try:
        from app.speech.speech_providers import release_whisper_model

        release_whisper_model()
    except Exception:
        pass
    gc.collect()


def generate_answer(question: str, context: str, system: str = SYSTEM_PROMPT) -> LLMResult:
    """Generate a grounded answer. Falls back to deterministic local mode."""
    p = provider_name()
    if p == "openai":
        return _openai(question, context, system, base_url=settings.OPENAI_BASE_URL, api_key=settings.OPENAI_API_KEY, model=settings.OPENAI_MODEL)
    if p == "local_llm":
        # Local CPU models (e.g. Ollama llama3 8B) can take a while to load/warm the first time.
        # On memory-tight machines free cached NLLB/Whisper models first; otherwise
        # Ollama can fail with "unable to allocate CPU_REPACK buffer".
        available = available_memory_mb()
        if available is None or available < 6500:
            release_other_local_models()
        return _openai(question, context, system, base_url=settings.LOCAL_LLM_BASE_URL, api_key="local",
                       model=settings.LOCAL_LLM_MODEL, timeout=300.0)
    if p == "anthropic":
        return _anthropic(question, context, system)
    return LLMResult(text=_local_grounded_answer(question, context), provider="local_fallback", grounded=True)


def _openai(question: str, context: str, system: str, *, base_url: str, api_key: str, model: str,
            timeout: float = 60.0) -> LLMResult:
    import httpx

    user = f"EVIDENCE FROM PATIENT'S RECORDS:\n{context}\n\nQUESTION: {question}"
    try:
        resp = httpx.post(
            base_url.rstrip("/") + "/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": model,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                "temperature": 0.1,
                "max_tokens": 900,
            },
            timeout=timeout,
        )
        resp.raise_for_status()
        data = resp.json()
        text = data["choices"][0]["message"]["content"]
        return LLMResult(text=text, provider="openai" if api_key != "local" else "local_llm", grounded=True)
    except Exception as exc:  # noqa: BLE001
        # Honest degradation to local grounded mode; never fabricate.
        return LLMResult(
            text=_local_grounded_answer(question, context)
            + f"\n\n[Note: configured AI provider unavailable ({type(exc).__name__}); answered with local grounded retrieval.]",
            provider="local_fallback", grounded=True,
        )


def _anthropic(question: str, context: str, system: str) -> LLMResult:
    import httpx

    try:
        resp = httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": settings.ANTHROPIC_API_KEY, "anthropic-version": "2023-06-01", "Content-Type": "application/json"},
            json={
                "model": settings.ANTHROPIC_MODEL,
                "max_tokens": 1024,
                "system": system,
                "messages": [{"role": "user", "content": f"EVIDENCE:\n{context}\n\nQUESTION: {question}"}],
            },
            timeout=60.0,
        )
        resp.raise_for_status()
        data = resp.json()
        text = "".join(block.get("text", "") for block in data.get("content", []))
        return LLMResult(text=text, provider="anthropic", grounded=True)
    except Exception as exc:  # noqa: BLE001
        return LLMResult(
            text=_local_grounded_answer(question, context)
            + f"\n\n[Note: configured AI provider unavailable ({type(exc).__name__}); answered with local grounded retrieval.]",
            provider="local_fallback", grounded=True,
        )


def _local_grounded_answer(question: str, context: str) -> str:
    """Deterministic grounded answer when no LLM is configured.

    Does NOT generate clinical content; it surfaces retrieved evidence verbatim.
    """
    from app.ai.rag import local_synthesize  # local import to avoid cycle

    return local_synthesize(question, context)
