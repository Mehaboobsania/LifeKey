# speech-services

Multilingual speech + translation.

**Implementation lives in `backend/app/speech/`.**

- `languages.py` — language registry. Prioritised: Telugu (te), Hindi (hi), Urdu (ur), English (en), Tamil (ta), Kannada (kn), Malayalam (ml), Bengali (bn); expandable. Code-switching supported where the speech engine allows.
- `translation.py` — `TRANSLATION_PROVIDER` abstraction: `local_simulation` (default; **not a real translation**; original shown; tiny demo glossary; uncertain=true), `azure`, `openai`, `google`. Honest fallback.
- `speech_providers.py` — `SPEECH_PROVIDER` STT + `TTS_PROVIDER`. `local_simulation` (no live transcription; text simulation mode); `azure`/`openai` adapters require credentials; browser TTS client-side. Never invents medication/dosage; original preserved; human interpreter fallback.
- Live consultation: WebSocket `/api/v1/consultations/ws/{id}` + REST turns. Explicit consent from BOTH participants; mic indicator; start/stop/pause; **audio retention off by default**; no background listening; uncertain flagged; human interpreter fallback for critical comms.

## Configuration

```
SPEECH_PROVIDER=local_simulation     # local_simulation | azure | google | openai
TRANSLATION_PROVIDER=local_simulation
TTS_PROVIDER=browser                 # browser | azure | google | openai | local_simulation
AZURE_SPEECH_KEY=
AZURE_SPEECH_REGION=
AUDIO_RETENTION_DEFAULT=false
```

Honest status is exposed at `GET /api/v1/consultations/provider-status`. **Live speech/translation is NOT claimed to work without configured providers**; a clearly-labelled text/audio simulation mode is provided.
