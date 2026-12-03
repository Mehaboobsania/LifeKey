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

import json
from dataclasses import dataclass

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


def generate_answer(question: str, context: str, system: str = SYSTEM_PROMPT) -> LLMResult:
    """Generate a grounded answer. Falls back to deterministic local mode."""
    p = provider_name()
    if p == "openai":
        return _openai(question, context, system, base_url=settings.OPENAI_BASE_URL, api_key=settings.OPENAI_API_KEY, model=settings.OPENAI_MODEL)
    if p == "local_llm":
        return _openai(question, context, system, base_url=settings.LOCAL_LLM_BASE_URL, api_key="local", model=settings.LOCAL_LLM_MODEL)
    if p == "anthropic":
        return _anthropic(question, context, system)
    return LLMResult(text=_local_grounded_answer(question, context), provider="local_fallback", grounded=True)


def _openai(question: str, context: str, system: str, *, base_url: str, api_key: str, model: str) -> LLMResult:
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
            },
            timeout=60.0,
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
