"""Speech-to-text and text-to-speech provider adapters.

SPEECH_PROVIDER:
  - "auto" (default): use the best genuinely available engine:
        1. faster_whisper_local (offline Whisper via faster-whisper)
        2. openai / azure (only when credentials are configured)
        3. local_simulation (honest: no live transcription; text hints only)
  - "faster_whisper_local": local Whisper model, downloaded once then offline.
  - "azure"/"openai": functional cloud adapters; require credentials.
  - "local_simulation": NO live transcription. Caller supplies transcript text
    (text simulation mode) or audio is stored unprocessed; clearly labelled.

Audio capture happens ONLY after explicit consent; audio retention is disabled
by default. No background listening. Unclear audio => uncertain=true; medication
names/dosages are never invented. Original transcript preserved separately.
"""
from __future__ import annotations

import importlib.util
import io
import math
import threading
from dataclasses import dataclass

from app.core.config import settings

_LOCK = threading.Lock()
_RUN_LOCK = threading.Lock()
_MODEL_CACHE: dict[str, object] = {}

# Languages Whisper handles well out of the box (subset relevant to LIFEKEY).
WHISPER_LANGUAGES = {"en", "te", "hi", "ur", "ta", "kn", "ml", "bn", "mr", "gu", "pa"}

_AZURE_LOCALES = {
    "en": "en-IN", "te": "te-IN", "hi": "hi-IN", "ur": "ur-IN", "ta": "ta-IN",
    "kn": "kn-IN", "ml": "ml-IN", "bn": "bn-IN", "mr": "mr-IN", "gu": "gu-IN", "pa": "pa-IN",
}


@dataclass
class TranscriptionResult:
    text: str
    language: str
    provider: str
    confidence: float
    uncertain: bool
    note: str = ""


def _has(module: str) -> bool:
    try:
        return importlib.util.find_spec(module) is not None
    except Exception:
        return False


def _faster_whisper_installed() -> bool:
    return _has("faster_whisper")


def speech_provider_name() -> str:
    p = settings.SPEECH_PROVIDER.strip().lower()
    if p == "auto":
        if _faster_whisper_installed():
            return "faster_whisper_local"
        if settings.OPENAI_API_KEY:
            return "openai"
        if settings.AZURE_SPEECH_KEY and settings.AZURE_SPEECH_REGION:
            return "azure"
        return "local_simulation"
    if p == "faster_whisper_local" and not _faster_whisper_installed():
        return "local_simulation"
    if p == "azure" and not (settings.AZURE_SPEECH_KEY and settings.AZURE_SPEECH_REGION):
        return "local_simulation"
    if p == "openai" and not settings.OPENAI_API_KEY:
        return "local_simulation"
    return p


def speech_capabilities() -> dict:
    return {
        "configured": settings.SPEECH_PROVIDER,
        "effective": speech_provider_name(),
        "faster_whisper_local": _faster_whisper_installed(),
        "whisper_model": settings.WHISPER_MODEL,
        "openai": bool(settings.OPENAI_API_KEY),
        "azure": bool(settings.AZURE_SPEECH_KEY and settings.AZURE_SPEECH_REGION),
        "offline_capable": _faster_whisper_installed(),
        "browser_web_speech_hint": "The web UI also supports the browser Web Speech API where available.",
        "languages": sorted(WHISPER_LANGUAGES),
    }


def transcribe(audio_bytes: bytes | None, *, language: str = "en", hint_text: str | None = None,
               mime_type: str = "audio/wav") -> TranscriptionResult:
    """Transcribe audio with a real engine when available, else honest fallback."""
    p = speech_provider_name()

    if audio_bytes:
        if p == "faster_whisper_local":
            result = _faster_whisper_transcribe(audio_bytes, language)
            if result is not None:
                return result
        elif p == "openai":
            result = _openai_transcribe(audio_bytes, language)
            if result is not None:
                return result
        elif p == "azure":
            result = _azure_transcribe(audio_bytes, language)
            if result is not None:
                return result
        elif p == "local_simulation":
            return TranscriptionResult(
                "", language, "local_simulation", 0.0, True,
                "No live speech-to-text engine is configured. Audio was received but NOT transcribed. "
                "Install the local extra (backend/requirements-local-ai.txt) or configure a provider.",
            )
        # A real engine was configured but failed (bad/unsupported audio, model download
        # problem, ...). Say so honestly instead of falling through to "no audio".
        return TranscriptionResult(
            "", language, p, 0.0, True,
            f"Speech engine '{p}' could not transcribe this audio (unsupported/corrupt audio or engine error). "
            "No text was fabricated. Try WAV/MP3/M4A or check backend logs.",
        )

    if hint_text:
        return TranscriptionResult(
            hint_text, language, "text_input", 1.0, False,
            "Transcript supplied as text by the user (not machine-transcribed).",
        )
    return TranscriptionResult(
        "", language, p if p != "local_simulation" else "local_simulation", 0.0, True,
        "No audio or transcript supplied.",
    )


def release_whisper_model() -> bool:
    """Drop the cached Whisper model to free RAM for a local LLM/NLLB.

    Returns False if a transcription is currently running (never interrupts it).
    """
    if not _RUN_LOCK.acquire(blocking=False):
        return False
    had_model = False
    try:
        with _LOCK:
            had_model = "model" in _MODEL_CACHE
            _MODEL_CACHE.clear()
    finally:
        _RUN_LOCK.release()
    if had_model:
        import gc

        gc.collect()
    return had_model


def _whisper_model():
    with _LOCK:
        key = (settings.WHISPER_MODEL, settings.WHISPER_DEVICE, settings.WHISPER_COMPUTE_TYPE)
        if "model" not in _MODEL_CACHE or _MODEL_CACHE.get("key") != key:
            # On memory-tight hosts unload a loopback Ollama LLM before loading Whisper.
            try:
                from app.ai.provider import ensure_local_llm_memory

                ensure_local_llm_memory(1600)
            except Exception:
                pass
            from faster_whisper import WhisperModel  # type: ignore

            _MODEL_CACHE["model"] = WhisperModel(
                settings.WHISPER_MODEL,
                device=settings.WHISPER_DEVICE,
                compute_type=settings.WHISPER_COMPUTE_TYPE,
            )
            _MODEL_CACHE["key"] = key
        return _MODEL_CACHE["model"]


def _faster_whisper_transcribe(audio_bytes: bytes, language: str) -> TranscriptionResult | None:
    """REAL local transcription via faster-whisper (CTranslate2). Offline after first model download."""
    try:
        with _RUN_LOCK:
            model = _whisper_model()
            kwargs = {"beam_size": 5, "vad_filter": True}
            if language in WHISPER_LANGUAGES:
                kwargs["language"] = language
            segments, info = model.transcribe(io.BytesIO(audio_bytes), **kwargs)
            chunks: list[str] = []
            logprobs: list[float] = []
            for segment in segments:
                if segment.text.strip():
                    chunks.append(segment.text.strip())
                    if getattr(segment, "avg_logprob", None) is not None:
                        logprobs.append(float(segment.avg_logprob))
            text = " ".join(chunks).strip()
            confidence = math.exp(sum(logprobs) / len(logprobs)) if logprobs else (0.5 if text else 0.0)
            detected = getattr(info, "language", language) or language
            return TranscriptionResult(
                text, detected, "faster_whisper_local", max(0.0, min(1.0, confidence)), not text or confidence < 0.55,
                note="Local Whisper transcription; unclear words are not invented. Human review required for clinical use.",
            )
    except Exception:
        return None


def _openai_transcribe(audio_bytes: bytes, language: str) -> TranscriptionResult | None:
    try:
        import httpx

        resp = httpx.post(
            settings.OPENAI_BASE_URL.rstrip("/") + "/audio/transcriptions",
            headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
            files={"file": ("audio.wav", audio_bytes, "audio/wav")},
            data={"model": "whisper-1", "language": language},
            timeout=60.0,
        )
        resp.raise_for_status()
        text = resp.json().get("text", "")
        return TranscriptionResult(text, language, "openai", 0.7, not bool(text))
    except Exception:
        return None


def _azure_transcribe(audio_bytes: bytes, language: str) -> TranscriptionResult | None:
    try:
        import httpx

        locale = _AZURE_LOCALES.get(language, "en-IN")
        url = (
            f"https://{settings.AZURE_SPEECH_REGION}.stt.speech.microsoft.com"
            f"/speech/recognition/conversation/cognitiveservices/v1?language={locale}"
        )
        resp = httpx.post(
            url,
            headers={
                "Ocp-Apim-Subscription-Key": settings.AZURE_SPEECH_KEY,
                "Content-Type": "audio/wav; codecs=audio/pcm; samplerate=16000",
                "Accept": "application/json",
            },
            content=audio_bytes,
            timeout=60.0,
        )
        resp.raise_for_status()
        data = resp.json()
        if str(data.get("RecognitionStatus", "")).lower() != "success":
            return None
        text = data.get("DisplayText", "")
        confidence = float(data.get("Confidence", 0.0) or 0.0)
        return TranscriptionResult(text, language, "azure", confidence, not text)
    except Exception:
        return None


# --------------------------------------------------------------------------- #
# Text to speech
# --------------------------------------------------------------------------- #
def tts_provider_name() -> str:
    return settings.TTS_PROVIDER.lower()


def tts_available() -> bool:
    """Whether server-side TTS is genuinely configured. Browser TTS handled client-side."""
    p = tts_provider_name()
    if p == "browser":
        return True  # client-side speechSynthesis
    if p == "azure":
        return bool(settings.AZURE_SPEECH_KEY and settings.AZURE_SPEECH_REGION)
    if p == "openai":
        return bool(settings.OPENAI_API_KEY)
    return False


def synthesize(text: str, language: str = "en") -> tuple[bytes | None, str]:
    """Server-side TTS. Returns (audio_bytes, provider). None => use browser TTS / simulation."""
    p = tts_provider_name()
    if p == "openai" and settings.OPENAI_API_KEY:
        try:
            import httpx

            resp = httpx.post(
                settings.OPENAI_BASE_URL.rstrip("/") + "/audio/speech",
                headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                json={"model": "tts-1", "voice": "alloy", "input": text},
                timeout=60.0,
            )
            resp.raise_for_status()
            return resp.content, "openai"
        except Exception:
            return None, "local_simulation"
    return None, p  # browser | local_simulation
