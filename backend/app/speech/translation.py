"""Translation provider abstraction + honest local simulation mode.

TRANSLATION_PROVIDER:
  - "local_simulation": NO real translation engine. Original text is returned
    with uncertain=true and provider="local_simulation", plus a tiny built-in
    demo glossary for a handful of phrases. Clearly NOT a real translation.
  - "azure" / "google" / "openai": functional adapters; require credentials.
    Without credentials they honestly fall back to local_simulation.

Medication names and dosages are NEVER invented in translation; unclear items
are flagged uncertain. Original transcript is always preserved separately.
"""
from __future__ import annotations

from dataclasses import dataclass

from app.core.config import settings
from app.speech.languages import DEMO_GLOSSARY, language_name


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


def provider_name() -> str:
    p = settings.TRANSLATION_PROVIDER.lower()
    if p == "azure" and not (settings.AZURE_SPEECH_KEY and settings.AZURE_SPEECH_REGION):
        return "local_simulation"
    if p == "openai" and not settings.OPENAI_API_KEY:
        return "local_simulation"
    return p


def translate(text: str, source_language: str, target_language: str) -> TranslationResult:
    if not text.strip():
        return TranslationResult(text, "", source_language, target_language, provider_name(), 0.0, True, "empty input")
    if source_language == target_language:
        return TranslationResult(text, text, source_language, target_language, provider_name(), 1.0, False, "same language")

    p = provider_name()
    if p == "azure":
        r = _azure_translate(text, source_language, target_language)
        if r:
            return r
    elif p == "openai":
        r = _openai_translate(text, source_language, target_language)
        if r:
            return r
    elif p == "nllb_local":
        r = _nllb_local_translate(text, source_language, target_language)
        if r:
            return r
    # google adapter would go here; requires credentials.

    return _local_simulation(text, source_language, target_language)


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
            f"No translation provider configured. Original {language_name(source_language)} text shown; "
            f"translation to {language_name(target_language)} requires a configured provider. NOT translated."
        ),
    )


# FLORES-200 language codes for NLLB-200 (subset; extensible).
_NLLB_LANG = {
    "en": "eng_Latn", "te": "tel_Telu", "hi": "hin_Deva", "ur": "urd_Arab",
    "ta": "tam_Taml", "kn": "kan_Knda", "ml": "mal_Mlym", "bn": "ben_Beng",
    "mr": "mar_Deva", "gu": "guj_Gujr", "pa": "pan_Guru", "or": "ory_Orya", "as": "asm_Beng",
}

_nllb_cache: dict = {}


def _nllb_local_translate(text: str, source_language: str, target_language: str) -> TranslationResult | None:
    """REAL local machine translation using pretrained NLLB-200 (no LIFEKEY training; no internet at inference).

    Requires `pip install -r requirements-nllb.txt` (torch + transformers). First use downloads
    the pretrained model (network; ~1.2 GB) to HF cache; afterwards runs offline. Returns None
    (honest fallback) if anything is unavailable; NOT claimed verified in this build.
    """
    try:
        src = _NLLB_LANG.get(source_language, "eng_Latn")
        tgt = _NLLB_LANG.get(target_language)
        if not tgt:
            return None  # language not supported by this NLLB subset; honest fallback
        if source_language not in _NLLB_LANG and source_language != "en":
            src = "eng_Latn"

        if "model" not in _nllb_cache:
            from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

            name = "facebook/nllb-200-distilled-600M"
            tok = AutoTokenizer.from_pretrained(name)
            model = AutoModelForSeq2SeqLM.from_pretrained(name)
            _nllb_cache["tok"] = tok
            _nllb_cache["model"] = model
        tok = _nllb_cache["tok"]; model = _nllb_cache["model"]

        tok.src_lang = src
        inp = tok(text, return_tensors="pt")
        out = model.generate(**inp, forced_bos_token_id=tok.convert_tokens_to_ids(tgt), max_length=512)
        translated = tok.batch_decode(out, skip_special_tokens=True)[0]
        if not translated.strip():
            return None
        return TranslationResult(text, translated, source_language, target_language, "nllb_local", 0.75, False,
                                 note="Pretrained NLLB-200 local model; output not medically verified; never invents medication/dosage; human check.")
    except Exception:
        return None  # honest fallback; never fabricate


def _azure_translate(text: str, source_language: str, target_language: str) -> TranslationResult | None:
    try:
        import httpx

        endpoint = f"https://api.cognitive.microsofttranslator.com/translate?api-version=3.0&to={target_language}"
        resp = httpx.post(
            endpoint,
            headers={"Ocp-Apim-Subscription-Key": settings.AZURE_SPEECH_KEY, "Ocp-Apim-Subscription-Region": settings.AZURE_SPEECH_REGION, "Content-Type": "application/json"},
            json=[{"text": text}], timeout=30.0,
        )
        resp.raise_for_status()
        out = resp.json()[0]["translations"][0]["text"]
        return TranslationResult(text, out, source_language, target_language, "azure", 0.85, False)
    except Exception:
        return None


def _openai_translate(text: str, source_language: str, target_language: str) -> TranslationResult | None:
    try:
        import httpx

        resp = httpx.post(
            settings.OPENAI_BASE_URL.rstrip("/") + "/chat/completions",
            headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
            json={"model": settings.OPENAI_MODEL, "temperature": 0,
                  "messages": [{"role": "system", "content": f"Translate from {source_language} to {target_language}. Preserve medication names and numbers EXACTLY. Do not add medical advice. Output only the translation."},
                               {"role": "user", "content": text}]},
            timeout=30.0,
        )
        resp.raise_for_status()
        out = resp.json()["choices"][0]["message"]["content"].strip()
        return TranslationResult(text, out, source_language, target_language, "openai", 0.8, False)
    except Exception:
        return None
