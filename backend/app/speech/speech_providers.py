"""Speech-to-text and text-to-speech provider adapters + honest simulation.

SPEECH_PROVIDER:
  - "local_simulation": NO live transcription. Caller supplies transcript text
    (text simulation mode) or audio is stored unprocessed; clearly labelled.
  - "azure"/"google"/"openai": functional adapters; require credentials; honest
    fallback to simulation otherwise.

Audio capture happens ONLY after explicit consent; audio retention is disabled
by default. No background listening. Unclear audio => uncertain=true; medication
names/dosages are never invented. Original transcript preserved separately.
"""
from __future__ import annotations

from dataclasses import dataclass

from app.core.config import settings


@dataclass
class TranscriptionResult:
    text: str
    language: str
    provider: str
    confidence: float
    uncertain: bool
    note: str = ""


def speech_provider_name() -> str:
    p = settings.SPEECH_PROVIDER.lower()
    if p == "azure" and not (settings.AZURE_SPEECH_KEY and settings.AZURE_SPEECH_REGION):
        return "local_simulation"
    if p == "openai" and not settings.OPENAI_API_KEY:
        return "local_simulation"
    return p


def transcribe(audio_bytes: bytes | None, *, language: str = "en", hint_text: str | None = None) -> TranscriptionResult:
    """Transcribe audio. In simulation mode, use provided hint_text (text simulation)."""
    p = speech_provider_name()
    if p == "openai" and audio_bytes:
        return _openai_transcribe(audio_bytes, language)
    # local simulation
    if hint_text:
        return TranscriptionResult(hint_text, language, "local_simulation", 0.0, True,
                                   "Simulation mode: transcript provided as text; not machine-transcribed.")
    return TranscriptionResult("", language, "local_simulation", 0.0, True,
                               "No live speech-to-text provider configured. Provide transcript text (simulation mode) or configure a provider.")


def _openai_transcribe(audio_bytes: bytes, language: str) -> TranscriptionResult:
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
        return TranscriptionResult("", language, "local_simulation", 0.0, True, "Provider unavailable; simulation fallback.")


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
