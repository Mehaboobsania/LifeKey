"""Memory guards so local CPU engines can coexist on a 16 GB machine."""
from __future__ import annotations

from app.ai import provider
from app.ai.provider import LLMResult
from app.core.config import settings
from app.speech import speech_providers
from app.speech import translation


def test_available_memory_probe_returns_positive_or_unknown():
    value = provider.available_memory_mb()
    assert value is None or (isinstance(value, int) and value > 0)


def test_release_local_llm_never_pokes_remote_endpoints(monkeypatch):
    monkeypatch.setattr(settings, "AI_PROVIDER", "local_llm")
    monkeypatch.setattr(settings, "LOCAL_LLM_BASE_URL", "https://api.example.com/v1")
    called = {"n": 0}
    import httpx

    monkeypatch.setattr(httpx, "post", lambda *a, **k: called.__setitem__("n", called["n"] + 1))
    assert provider.release_local_llm() is False
    assert called["n"] == 0


def test_ensure_local_llm_memory_unloads_only_when_low(monkeypatch):
    monkeypatch.setattr(settings, "AI_PROVIDER", "local_llm")
    calls = {"n": 0}
    monkeypatch.setattr(provider, "release_local_llm", lambda: calls.__setitem__("n", calls["n"] + 1) or True)

    monkeypatch.setattr(provider, "available_memory_mb", lambda: 1000)
    assert provider.ensure_local_llm_memory(4500) is True
    assert calls["n"] == 1

    monkeypatch.setattr(provider, "available_memory_mb", lambda: 9000)
    assert provider.ensure_local_llm_memory(4500) is False
    assert calls["n"] == 1


def test_ensure_local_llm_memory_noop_for_non_local_provider(monkeypatch):
    monkeypatch.setattr(settings, "AI_PROVIDER", "local")
    monkeypatch.setattr(provider, "available_memory_mb", lambda: 100)
    called = {"n": 0}
    monkeypatch.setattr(provider, "release_local_llm", lambda: called.__setitem__("n", called["n"] + 1) or True)
    assert provider.ensure_local_llm_memory(4500) is False
    assert called["n"] == 0


def test_generate_answer_frees_other_models_when_memory_is_tight(monkeypatch):
    monkeypatch.setattr(settings, "AI_PROVIDER", "local_llm")
    monkeypatch.setattr(settings, "LOCAL_LLM_BASE_URL", "http://127.0.0.1:11434/v1")
    monkeypatch.setattr(provider, "available_memory_mb", lambda: 1000)
    freed = {"n": 0}
    monkeypatch.setattr(provider, "release_other_local_models", lambda: freed.__setitem__("n", freed["n"] + 1))
    monkeypatch.setattr(
        provider, "_openai",
        lambda *a, **k: LLMResult(text="grounded answer", provider="local_llm", grounded=True),
    )
    result = provider.generate_answer("q", "evidence")
    assert result.provider == "local_llm"
    assert freed["n"] == 1


def test_generate_answer_keeps_models_when_plenty_of_memory(monkeypatch):
    monkeypatch.setattr(settings, "AI_PROVIDER", "local_llm")
    monkeypatch.setattr(settings, "LOCAL_LLM_BASE_URL", "http://127.0.0.1:11434/v1")
    monkeypatch.setattr(provider, "available_memory_mb", lambda: 16000)
    freed = {"n": 0}
    monkeypatch.setattr(provider, "release_other_local_models", lambda: freed.__setitem__("n", freed["n"] + 1))
    monkeypatch.setattr(
        provider, "_openai",
        lambda *a, **k: LLMResult(text="grounded answer", provider="local_llm", grounded=True),
    )
    assert provider.generate_answer("q", "evidence").provider == "local_llm"
    assert freed["n"] == 0


def test_release_other_local_models_calls_both_cleanups(monkeypatch):
    calls = []
    monkeypatch.setattr(translation, "release_nllb", lambda: calls.append("nllb") or True)
    monkeypatch.setattr(speech_providers, "release_whisper_model", lambda: calls.append("whisper") or True)
    provider.release_other_local_models()
    assert calls == ["nllb", "whisper"]


def test_nllb_worker_stop_is_safe_when_not_started():
    worker = translation._NllbWorker()
    assert worker.running() is False
    assert worker.stop() is False
