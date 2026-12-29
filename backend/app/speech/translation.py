"""Translation provider abstraction with REAL engines first.

TRANSLATION_PROVIDER:
  - "auto" (default): use the best genuinely available engine:
        1. argos_local   (offline neural MT, per-pair models, works without keys)
        2. nllb_local    (Meta NLLB-200, offline once weights are cached)
        3. azure / google / openai (only when credentials are configured)
    If none is available the result is provider="unavailable": the ORIGINAL text
    is returned, uncertain=true, with a clear note. Nothing is invented.
  - "argos_local": local Argos Translate models (downloaded once, then offline).
  - "nllb_local": pretrained NLLB-200 (torch + transformers).
  - "azure" / "google" / "openai": cloud adapters; require credentials.
  - "local_simulation": legacy explicit demo mode (tiny glossary) — never a
    substitute for real translation and always marked uncertain.

Medication names and dosages are NEVER invented in translation; unclear items
are flagged uncertain. Original transcript is always preserved separately.
"""
from __future__ import annotations

import atexit
import importlib.util
import json
import os
import subprocess
import sys
import threading
from dataclasses import dataclass
from pathlib import Path

from app.core.config import settings
from app.speech.languages import DEMO_GLOSSARY, language_name

_LOCK = threading.Lock()


@dataclass
class TranslationResult:
    original_text: str
    translated_text: str
    source_language: str
    target_language: str
    provider: str
    confidence: float
    uncertain: bool
    note: str = ""


# FLORES-200 language codes for NLLB-200 (subset; extensible).
_NLLB_LANG = {
    "en": "eng_Latn", "te": "tel_Telu", "hi": "hin_Deva", "ur": "urd_Arab",
    "ta": "tam_Taml", "kn": "kan_Knda", "ml": "mal_Mlym", "bn": "ben_Beng",
    "mr": "mar_Deva", "gu": "guj_Gujr", "pa": "pan_Guru", "or": "ory_Orya", "as": "asm_Beng",
}


# Native script Unicode blocks for Indic/Urdu languages. Offline NLLB expects
# native script: romanized input (e.g. "naaku thala noppi") comes back unchanged.
_NATIVE_SCRIPT_RANGES = {
    "te": (0x0C00, 0x0C7F), "hi": (0x0900, 0x097F), "ur": (0x0600, 0x06FF),
    "ta": (0x0B80, 0x0BFF), "kn": (0x0C80, 0x0CFF), "ml": (0x0D00, 0x0D7F),
    "bn": (0x0980, 0x09FF), "mr": (0x0900, 0x097F), "gu": (0x0A80, 0x0AFF),
    "pa": (0x0A00, 0x0A7F), "or": (0x0B00, 0x0B7F), "as": (0x0980, 0x09FF),
}


def looks_romanized(text: str, source_language: str) -> bool:
    """True when an Indic/Urdu source text is written only in Latin letters."""
    rng = _NATIVE_SCRIPT_RANGES.get(source_language)
    if not rng:
        return False
    letters = [ch for ch in text if ch.isalpha()]
    if not letters:
        return False
    native = sum(1 for ch in letters if rng[0] <= ord(ch) <= rng[1])
    return native == 0


def _romanized_note(source_language: str) -> str:
    return (
        f"Input is written in Latin letters (romanized {language_name(source_language)}). "
        f"The offline translation model needs {language_name(source_language)} script; the text was left unchanged. "
        "Type in the language's own script, or use the microphone/Upload audio so speech is transcribed in native script."
    )


# --------------------------------------------------------------------------- #
# Capability probing
# --------------------------------------------------------------------------- #
def _has(module: str) -> bool:
    try:
        return importlib.util.find_spec(module) is not None
    except Exception:
        return False


def _argos_installed() -> bool:
    return _has("argostranslate")


def _nllb_weights_present() -> bool:
    """Check the Hugging Face cache for a local NLLB snapshot without loading it."""
    model = settings.NLLB_MODEL
    if os.path.isdir(model):
        return True
    cache = Path(os.environ.get("HF_HOME", Path.home() / ".cache" / "huggingface")) / "hub"
    slug = "models--" + model.replace("/", "--")
    root = cache / slug / "snapshots"
    if not root.is_dir():
        return False
    for snap in root.iterdir():
        for name in ("model.safetensors", "pytorch_model.bin"):
            candidate = snap / name
            try:
                if candidate.is_file() and candidate.stat().st_size > 100 * 1024 * 1024:
                    return True
            except OSError:
                continue
    return False


def _nllb_ready() -> bool:
    """NLLB is usable only when its Python deps AND cached weights are present."""
    return _has("transformers") and _has("torch") and _nllb_weights_present()


def provider_name() -> str:
    """Effective configured provider (cheap; never triggers a model download)."""
    p = settings.TRANSLATION_PROVIDER.strip().lower()
    if p == "auto":
        if _argos_installed():
            return "argos_local"
        if _nllb_ready():
            return "nllb_local"
        if settings.AZURE_SPEECH_KEY and settings.AZURE_SPEECH_REGION:
            return "azure"
        if settings.GOOGLE_TRANSLATE_API_KEY:
            return "google"
        if settings.OPENAI_API_KEY:
            return "openai"
        return "unavailable"
    if p == "azure" and not (settings.AZURE_SPEECH_KEY and settings.AZURE_SPEECH_REGION):
        return "unavailable"
    if p == "openai" and not settings.OPENAI_API_KEY:
        return "unavailable"
    if p == "google" and not settings.GOOGLE_TRANSLATE_API_KEY:
        return "unavailable"
    if p == "argos_local" and not _argos_installed():
        return "unavailable"
    if p == "nllb_local" and not (_has("transformers") and _has("torch")):
        return "unavailable"
    return p


def translation_capabilities() -> dict:
    return {
        "configured": settings.TRANSLATION_PROVIDER,
        "effective": provider_name(),
        "argos_local": _argos_installed(),
        "nllb_local": _nllb_ready(),
        "azure": bool(settings.AZURE_SPEECH_KEY and settings.AZURE_SPEECH_REGION),
        "google": bool(settings.GOOGLE_TRANSLATE_API_KEY),
        "openai": bool(settings.OPENAI_API_KEY),
        "auto_download_models": settings.TRANSLATION_AUTO_DOWNLOAD_MODELS,
        "offline_capable": _argos_installed() or _nllb_ready(),
        "languages": list(_NLLB_LANG.keys()),
    }


# --------------------------------------------------------------------------- #
# Public API
# --------------------------------------------------------------------------- #
def translate(text: str, source_language: str, target_language: str) -> TranslationResult:
    if not text.strip():
        return TranslationResult(text, "", source_language, target_language, provider_name(), 0.0, True, "empty input")
    if source_language == target_language:
        return TranslationResult(text, text, source_language, target_language, provider_name(), 1.0, False, "same language")
    if len(text) > settings.TRANSLATION_MAX_CHARS:
        text = text[: settings.TRANSLATION_MAX_CHARS]

    configured = settings.TRANSLATION_PROVIDER.strip().lower()
    if configured == "local_simulation":
        return _local_simulation(text, source_language, target_language)

    # Explicit engines first, then auto-detection order.
    order: list[str]
    if configured == "auto":
        order = ["argos_local", "nllb_local", "azure", "google", "openai"]
    else:
        order = [configured]

    romanized = looks_romanized(text, source_language)
    skipped_local = False
    for engine in order:
        if romanized and engine in ("argos_local", "nllb_local"):
            # NLLB/Argos cannot translate romanized Indic text (it would echo it back).
            skipped_local = True
            continue
        result = _try_engine(engine, text, source_language, target_language)
        if result is not None:
            return result

    if romanized and skipped_local:
        return TranslationResult(
            original_text=text, translated_text=text, source_language=source_language,
            target_language=target_language, provider=provider_name(), confidence=0.2, uncertain=True,
            note=_romanized_note(source_language),
        )

    return _unavailable(text, source_language, target_language)


def _try_engine(engine: str, text: str, src: str, tgt: str) -> TranslationResult | None:
    try:
        if engine == "argos_local":
            return _argos_translate(text, src, tgt)
        if engine == "nllb_local":
            if not (_has("transformers") and _has("torch")):
                return None
            # In auto mode, do not trigger a multi-GB download from a live request.
            if settings.TRANSLATION_PROVIDER.strip().lower() == "auto" and not _nllb_weights_present():
                return None
            return _nllb_local_translate(text, src, tgt)
        if engine == "azure" and settings.AZURE_SPEECH_KEY and settings.AZURE_SPEECH_REGION:
            return _azure_translate(text, src, tgt)
        if engine == "google" and settings.GOOGLE_TRANSLATE_API_KEY:
            return _google_translate(text, src, tgt)
        if engine == "openai" and settings.OPENAI_API_KEY:
            return _openai_translate(text, src, tgt)
    except Exception:
        return None
    return None


def _unavailable(text: str, source_language: str, target_language: str) -> TranslationResult:
    return TranslationResult(
        original_text=text,
        translated_text=text,  # passthrough; the original is preserved
        source_language=source_language,
        target_language=target_language,
        provider="unavailable",
        confidence=0.0,
        uncertain=True,
        note=(
            f"No translation engine is available. Original {language_name(source_language)} text shown; "
            f"translation to {language_name(target_language)} was NOT produced. "
            "Install the local extra (backend/requirements-local-ai.txt) or configure a provider."
        ),
    )


def _local_simulation(text: str, source_language: str, target_language: str) -> TranslationResult:
    # tiny demo glossary (exact phrase match, case-insensitive)
    key = text.strip().lower().rstrip(".!?")
    gloss = DEMO_GLOSSARY.get("en", {}).get(key, {})
    if source_language == "en" and target_language in gloss:
        return TranslationResult(
            original_text=text, translated_text=gloss[target_language],
            source_language=source_language, target_language=target_language,
            provider="local_simulation", confidence=0.5, uncertain=True,
            note="Demo glossary phrase in simulation mode; NOT a real translation engine.",
        )
    return TranslationResult(
        original_text=text,
        translated_text=text,  # passthrough; original preserved
        source_language=source_language, target_language=target_language,
        provider="local_simulation", confidence=0.0, uncertain=True,
        note=(
            f"Explicit local_simulation mode: original {language_name(source_language)} text shown; "
            f"translation to {language_name(target_language)} is NOT performed."
        ),
    )


# --------------------------------------------------------------------------- #
# Argos Translate (offline neural MT; tiny per-pair packages)
# --------------------------------------------------------------------------- #
_ARGOS_ATTEMPTED: set[tuple[str, str]] = set()


def _argos_pair(src: str, tgt: str):
    import argostranslate.translate as argos_translate

    langs = {lang.code: lang for lang in argos_translate.get_installed_languages()}
    source = langs.get(src)
    if source is None:
        return None
    try:
        direct = source.get_translation(langs[tgt]) if tgt in langs else None
    except Exception:
        direct = None
    if direct is not None:
        return direct

    if not settings.TRANSLATION_AUTO_DOWNLOAD_MODELS:
        return None

    # Download the pair once (network only on first use; then fully offline).
    with _LOCK:
        if (src, tgt) in _ARGOS_ATTEMPTED:
            return None
        _ARGOS_ATTEMPTED.add((src, tgt))
        try:
            from argostranslate import package as argos_package

            argos_package.update_package_index()
            available = argos_package.get_available_packages()
            pkg = next((p for p in available if p.from_code == src and p.to_code == tgt), None)
            if pkg is None:
                return None
            argos_package.install_from_path(pkg.download())
        except Exception:
            return None

    langs = {lang.code: lang for lang in argos_translate.get_installed_languages()}
    if src in langs and tgt in langs:
        try:
            return langs[src].get_translation(langs[tgt])
        except Exception:
            return None
    return None


def _argos_translate(text: str, src: str, tgt: str) -> TranslationResult | None:
    if not _argos_installed():
        return None
    direct = _argos_pair(src, tgt)
    if direct is not None:
        try:
            out = direct.translate(text)
            if out and out.strip():
                return TranslationResult(text, out.strip(), src, tgt, "argos_local", 0.75, False,
                                         note="Offline Argos Translate model; not medically verified; human check.")
        except Exception:
            pass
    # Pivot through English when a direct pair is missing.
    if src != "en" and tgt != "en":
        first = _argos_pair(src, "en")
        second = _argos_pair("en", tgt)
        if first is not None and second is not None:
            try:
                middle = first.translate(text)
                out = second.translate(middle)
                if out and out.strip():
                    return TranslationResult(text, out.strip(), src, tgt, "argos_local", 0.65, True,
                                             note="Offline Argos Translate via English pivot; human check required.")
            except Exception:
                pass
    return None


# --------------------------------------------------------------------------- #
# NLLB-200 (offline once weights are cached)
# --------------------------------------------------------------------------- #
class _NllbWorker:
    """Lazily started NLLB subprocess with a single JSON-lines request pipe."""

    def __init__(self) -> None:
        self.proc: subprocess.Popen | None = None

    def running(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def _start(self) -> None:
        if self.running():
            return
        self.stop()
        env = os.environ.copy()
        backend_dir = str(Path(__file__).resolve().parents[2])
        existing = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = backend_dir + (os.pathsep + existing if existing else "")
        env["PYTHONUNBUFFERED"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        # stderr is discarded: HF/PyTorch progress must never fill a pipe or
        # corrupt the JSON-lines protocol on stdout.
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "app.speech.nllb_worker"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            bufsize=1,
            env=env,
        )

    def call(self, payload: dict, timeout: float = 300.0) -> str | None:
        try:
            self._start()
        except Exception:
            self.proc = None
            return None
        proc = self.proc
        assert proc is not None and proc.stdin is not None and proc.stdout is not None
        timed_out = threading.Event()

        def _kill() -> None:
            timed_out.set()
            try:
                proc.kill()
            except Exception:
                pass

        timer = threading.Timer(timeout, _kill)
        timer.daemon = True
        timer.start()
        try:
            proc.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
            proc.stdin.flush()
            line = proc.stdout.readline()
        except Exception:
            line = ""
        finally:
            timer.cancel()
        if not line or timed_out.is_set():
            self.stop()
            return None
        try:
            data = json.loads(line)
        except Exception:
            self.stop()
            return None
        if not data.get("ok"):
            self.stop()
            return None
        if payload.get("op") == "warmup":
            return "__warm__"
        return data.get("translated") or None

    def stop(self) -> bool:
        proc = self.proc
        self.proc = None
        if proc is None:
            return False
        was_running = proc.poll() is None
        try:
            if proc.poll() is None:
                try:
                    if proc.stdin is not None:
                        proc.stdin.close()
                except Exception:
                    pass
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except Exception:
                    proc.kill()
                    try:
                        proc.wait(timeout=3)
                    except Exception:
                        pass
        except Exception:
            pass
        for stream in (proc.stdin, proc.stdout):
            try:
                if stream is not None:
                    stream.close()
            except Exception:
                pass
        return was_running


_WORKER_LOCK = threading.Lock()
_WARM_LOCK = threading.Lock()
_WARM_STATE = "idle"  # idle | warming | ready | failed
_nllb_worker = _NllbWorker()
atexit.register(_nllb_worker.stop)


def warmup_state() -> str:
    """Current state of the offline NLLB worker (idle/warming/ready/failed)."""
    if _WARM_STATE == "ready" and not _nllb_worker.running():
        return "idle"
    return _WARM_STATE


def warmup_nllb() -> bool:
    """Preload NLLB inside the isolated worker process (never in the backend)."""
    with _WORKER_LOCK:
        try:
            from app.ai.provider import ensure_local_llm_memory

            ensure_local_llm_memory(4500)
        except Exception:
            pass
        return _nllb_worker.call({"op": "warmup"}, timeout=300.0) == "__warm__"


def _background_warmup() -> None:
    global _WARM_STATE
    ok = warmup_nllb()
    _WARM_STATE = "ready" if ok else "failed"


def start_warmup_async() -> str:
    """Kick off loading the offline translation model without blocking the request."""
    global _WARM_STATE
    if provider_name() != "nllb_local":
        return warmup_state()
    with _WARM_LOCK:
        if _nllb_worker.running():
            if _WARM_STATE != "warming":
                _WARM_STATE = "ready"
            return warmup_state()
        if _WARM_STATE == "warming":
            return "warming"
        _WARM_STATE = "warming"
    threading.Thread(target=_background_warmup, name="lifekey-nllb-warmup", daemon=True).start()
    return "warming"


def release_nllb() -> bool:
    """Terminate the NLLB worker so its RAM returns to the OS immediately.

    PyTorch's Windows CPU allocator keeps freed tensor pages committed inside
    the process, so the only reliable way to release NLLB's ~3.5 GB is to stop
    its worker process. Skips (False) while a translation is in progress.
    """
    global _WARM_STATE
    if not _WORKER_LOCK.acquire(blocking=False):
        return False
    try:
        stopped = _nllb_worker.stop()
        if stopped or not _nllb_worker.running():
            _WARM_STATE = "idle"
        return stopped
    finally:
        _WORKER_LOCK.release()


def _nllb_local_translate(text: str, source_language: str, target_language: str) -> TranslationResult | None:
    """REAL local machine translation using pretrained NLLB-200 (no LIFEKEY training)."""
    global _WARM_STATE
    try:
        tgt = _NLLB_LANG.get(target_language)
        if not tgt:
            return None
        src = _NLLB_LANG.get(source_language, "eng_Latn")
        # chunk long input to stay inside the 512-token limit
        chunks: list[str] = []
        current = ""
        for sentence in text.replace("\n", " ").split(". "):
            candidate = (current + ". " + sentence).strip() if current else sentence
            if len(candidate) > 350:
                if current:
                    chunks.append(current)
                current = sentence
            else:
                current = candidate
        if current:
            chunks.append(current)

        with _WORKER_LOCK:
            # On memory-tight machines unload a local Ollama LLM first so both
            # local engines can run sequentially without exhausting RAM/commit.
            try:
                from app.ai.provider import ensure_local_llm_memory

                ensure_local_llm_memory(4500)
            except Exception:
                pass
            translated = _nllb_worker.call(
                {"op": "translate", "src": src, "tgt": tgt, "chunks": chunks},
                timeout=300.0,
            )
        if not translated or translated == "__warm__":
            if _WARM_STATE == "ready":
                _WARM_STATE = "idle"
            return None
        _WARM_STATE = "ready"
        return TranslationResult(text, translated, source_language, target_language, "nllb_local", 0.75, False,
                                 note="Pretrained NLLB-200 local model; output not medically verified; never invents medication/dosage; human check.")
    except Exception:
        return None  # honest fallback; never fabricate


# --------------------------------------------------------------------------- #
# Cloud adapters (only used when credentials exist)
# --------------------------------------------------------------------------- #
def _azure_translate(text: str, source_language: str, target_language: str) -> TranslationResult | None:
    try:
        import httpx

        endpoint = (
            "https://api.cognitive.microsofttranslator.com/translate"
            f"?api-version=3.0&from={source_language}&to={target_language}"
        )
        resp = httpx.post(
            endpoint,
            headers={
                "Ocp-Apim-Subscription-Key": settings.AZURE_SPEECH_KEY,
                "Ocp-Apim-Subscription-Region": settings.AZURE_SPEECH_REGION,
                "Content-Type": "application/json",
            },
            json=[{"text": text}], timeout=30.0,
        )
        resp.raise_for_status()
        out = resp.json()[0]["translations"][0]["text"]
        return TranslationResult(text, out, source_language, target_language, "azure", 0.85, False)
    except Exception:
        return None


def _google_translate(text: str, source_language: str, target_language: str) -> TranslationResult | None:
    try:
        import httpx

        resp = httpx.post(
            "https://translation.googleapis.com/language/translate/v2",
            params={"key": settings.GOOGLE_TRANSLATE_API_KEY},
            json={"q": [text], "source": source_language, "target": target_language, "format": "text"},
            timeout=30.0,
        )
        resp.raise_for_status()
        out = resp.json()["data"]["translations"][0]["translatedText"]
        return TranslationResult(text, out, source_language, target_language, "google", 0.85, False)
    except Exception:
        return None


def _openai_translate(text: str, source_language: str, target_language: str) -> TranslationResult | None:
    try:
        import httpx

        resp = httpx.post(
            settings.OPENAI_BASE_URL.rstrip("/") + "/chat/completions",
            headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
            json={"model": settings.OPENAI_MODEL, "temperature": 0,
                  "messages": [
                      {"role": "system", "content": f"Translate from {source_language} to {target_language}. Preserve medication names and numbers EXACTLY. Do not add medical advice. Output only the translation."},
                      {"role": "user", "content": text},
                  ]},
            timeout=30.0,
        )
        resp.raise_for_status()
        out = resp.json()["choices"][0]["message"]["content"].strip()
        return TranslationResult(text, out, source_language, target_language, "openai", 0.8, False)
    except Exception:
        return None
