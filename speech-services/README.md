# speech-services

Multilingual speech + translation. **Implementation lives in `backend/app/speech/`.**

- `languages.py` — language registry. Prioritised: Telugu (te), Hindi (hi), Urdu (ur), English (en), Tamil (ta), Kannada (kn), Malayalam (ml), Bengali (bn); expandable. Code-switching supported where the speech engine allows.
- `translation.py` — `TRANSLATION_PROVIDER=auto` (default) uses **real offline engines first**: `argos_local` (per-pair models), `nllb_local` (Meta NLLB-200), then cloud `azure` / `google` / `openai` when credentials exist. If none is available it returns the original text with `provider="unavailable"` — it never fakes a translation. `local_simulation` exists only when explicitly selected (tiny demo glossary, always `uncertain=true`).
- `speech_providers.py` — `SPEECH_PROVIDER=auto` (default) uses **offline Whisper** (`faster_whisper_local`) when installed, then `azure` / `openai` with credentials. `local_simulation` is the honest fallback (no live transcription; supply text). Browser TTS is client-side. Never invents medication/dosage; original preserved; human interpreter fallback.
- Live consultation: WebSocket `/api/v1/consultations/ws/{id}` + REST turns + `POST /api/v1/consultations/transcribe` (audio in memory, not retained). Explicit consent from BOTH participants; mic indicator; start/stop/pause; **audio retention off by default**; no background listening; uncertain flagged; human interpreter fallback for critical comms.

## Configuration

```
SPEECH_PROVIDER=auto                 # auto | faster_whisper_local | azure | openai | local_simulation
TRANSLATION_PROVIDER=auto            # auto | argos_local | nllb_local | azure | google | openai | local_simulation
TTS_PROVIDER=browser                 # browser | azure | google | openai | local_simulation
WHISPER_MODEL=small                  # tiny | base | small | medium | large-v3
WHISPER_DEVICE=cpu
WHISPER_COMPUTE_TYPE=int8
NLLB_MODEL=facebook/nllb-200-distilled-600M
TRANSLATION_AUTO_DOWNLOAD_MODELS=true
AZURE_SPEECH_KEY=
AZURE_SPEECH_REGION=
GOOGLE_TRANSLATE_API_KEY=
AUDIO_RETENTION_DEFAULT=false
```

## Install real local engines (no API keys)

```powershell
.\scripts\setup-local-ai.ps1                       # OCR + Whisper + NLLB
.\scripts\setup-local-ai.ps1 -Translation argos    # lighter per-pair translation
```

Models download once, then inference is offline. Honest status is exposed at `GET /api/v1/consultations/provider-status` and the global `GET /api/v1/system/capabilities` (also in **Settings**). The report distinguishes `real_local`, `configured`, `demo`, and `unavailable`; nothing is presented as working when it is not.
