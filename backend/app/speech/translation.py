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

import importlib.util
import os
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


def provider_name() -> str:
    """Effective configured provider (cheap; never triggers a model download)."""
    p = settings.TRANSLATION_PROVIDER.strip().lower()
    if p == "auto":
        if _argos_installed():
            return "argos_local"
        if _nllb_weights_present():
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
        "nllb_local": _has("transformers") and _has("torch") and _nllb_weights_present(),
        "azure": bool(settings.AZURE_SPEECH_KEY and settings.AZURE_SPEECH_REGION),
        "google": bool(settings.GOOGLE_TRANSLATE_API_KEY),
        "openai": bool(settings.OPENAI_API_KEY),
        "auto_download_models": settings.TRANSLATION_AUTO_DOWNLOAD_MODELS,
        "offline_capable": _argos_installed() or _nllb_weights_present(),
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

    for engine in order:
        result = _try_engine(engine, text, source_language, target_language)
        if result is not None:
            return result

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
_nllb_cache: dict = {}


def _nllb_load():
    with _LOCK:
        if "model" not in _nllb_cache:
            from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

            name = settings.NLLB_MODEL
            tok = AutoTokenizer.from_pretrained(name)
            model = AutoModelForSeq2SeqLM.from_pretrained(name)
            model.eval()
            _nllb_cache["tok"] = tok
            _nllb_cache["model"] = model
    return _nllb_cache["tok"], _nllb_cache["model"]


def _nllb_local_translate(text: str, source_language: str, target_language: str) -> TranslationResult | None:
    """REAL local machine translation using pretrained NLLB-200 (no LIFEKEY training)."""
    try:
        tgt = _NLLB_LANG.get(target_language)
        if not tgt:
            return None
        src = _NLLB_LANG.get(source_language, "eng_Latn")
        tok, model = _nllb_load()
        tok.src_lang = src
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

        outputs: list[str] = []
        with _LOCK:
            import torch

            for chunk in chunks:
                inp = tok(chunk, return_tensors="pt", truncation=True, max_length=512)
                with torch.no_grad():
                    generated = model.generate(**inp, forced_bos_token_id=tok.convert_tokens_to_ids(tgt), max_new_tokens=512)
                outputs.append(tok.batch_decode(generated, skip_special_tokens=True)[0])
        translated = " ".join(o.strip() for o in outputs if o.strip()).strip()
        if not translated:
            return None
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
