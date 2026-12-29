# LIFEKEY

**Patient-owned, AI-powered lifelong medical memory — built from the records you already have. Not an ABDM/ABHA portal.** Collects, processes, organises, validates and connects a person's medical history; enables authorised healthcare professionals, family members and caregivers under patient-controlled permissions; multilingual consultation assistant; emergency access; provenance + conflict resolution; portable exports (JSON/CSV/PDF/FHIR) with an optional, clearly-labelled ABDM sandbox connector.

> ⚠️ **LIFEKEY is a demonstration / educational application.** It is **NOT medical advice, NOT a medical device, and NOT regulatory-compliant out of the box.** All bundled data is **synthetic**. No real patient data. "Not documented" ≠ "does not exist". Nothing is claimed verified unless a human/provider verified it.

---

## LIFEKEY vs ABDM / ABHA — what is different

**ABDM/ABHA is national health infrastructure; LIFEKEY is a personal medical-memory layer.** Ayushman Bharat Digital Mission (ABDM) is India's government-led digital health ecosystem, operated by the National Health Authority (NHA). ABHA is the health account/ID within it. The ecosystem provides ABHA numbers/addresses, registries for facilities and health professionals, consent management and consent-based, interoperable record exchange between participating providers. It is built for the health system to connect — its value grows as hospitals, labs and clinics participate.

**LIFEKEY is deliberately not an ABDM/ABHA portal, registry, HIU/HIP or ABHA issuer.** It is a patient-owned application that starts with the records a person already holds — a phone photo of a paper prescription, a PDF from a local lab, a discharge summary from any hospital — and turns them into a verified, understandable personal memory that works every day.

| | ABDM / ABHA ecosystem | LIFEKEY |
|---|---|---|
| **Core purpose** | National digital health infrastructure: health IDs, registries, consent management and record exchange across participating providers. | A personal medical memory and action layer for one person/family: collect, verify, understand, share and use your own records. |
| **Starting point** | Records created or shared by ABDM-registered hospitals, labs and doctors through consent-based exchange. | Any PDF, photo or typed record the patient already has — even from a provider that is not digitally connected. No ABHA number or hospital login required. |
| **Identity** | ABHA number / ABHA address under ABDM. | LIFEKEY patient code (e.g. `LK-…`) + secure emergency QR. No ABHA needed. |
| **Record quality** | Exchange of source records across the ecosystem. | Provenance on every fact, verification status, duplicate detection, a conflict queue and patient confirmation — originals are never silently overwritten. |
| **Everyday use** | Link, discover and exchange records between participating systems. | Grounded Q&A with citations, multilingual consultation support, appointment-prep briefs, patient-language visit summaries, family/caregiver sharing with expiry and revocation, audit receipts. |
| **Emergency** | Provider-facing exchange and consent, not a bystander-friendly personal emergency flow. | Patient-controlled public snapshot on QR scan (no PIN), fuller profile with PIN or signed-in professional + reason, printable offline emergency card, views logged and notified. |
| **Relationship** | The national health ecosystem. | A complement, not a replacement. Works with **no ABDM at all**. FHIR export and an optional ABDM adapter are bridge points; the default adapter is a synthetic sandbox mock and **not real ABDM connectivity**. |

**What this means in the product:**
- LIFEKEY does **not** issue ABHA numbers or ABHA addresses, and is **not** a government registry or national record-exchange portal.
- Every core workflow works from the patient's own uploads: smart scan, review, timeline, memory integrity, cited Q&A, appointment prep, sharing, emergency QR.
- ABDM/ABHA appears only as an **optional connector**, clearly labelled demo-only — never as the product's identity or a prerequisite.
- The dedicated `/why-lifekey` page explains this difference in detail; the in-app footer, upload page and Settings keep the distinction clear without cluttering the concise landing page.

> **Honest status:** real ABDM/ABHA connectivity is **not** implemented in this build. It would require NHA HIU/HIP registration, credentials, callback endpoints and FHIR encryption. The bundled `ABDM_PROVIDER=sandbox_mock` returns synthetic demo data only. See [Integrations](#integrations-honest) and [Known limitations](#known-limitations).

---

## Stack

- **Frontend:** Next.js 14 (App Router), React 18, TypeScript, Tailwind CSS, accessible reusable components.
- **Backend:** Python 3.11, FastAPI, REST + WebSockets.
- **Database:** PostgreSQL (SQLAlchemy 2.0 + Alembic); **SQLite** zero-dependency local default (persists across restarts); pgvector optional.
- **AI:** configurable LLM provider (`local` deterministic fallback / OpenAI-compatible / Anthropic / local LLM); RAG with semantic + keyword retrieval; citations; no fabrication; no diagnosis.
- **OCR/doc processing:** PDF text extraction (pypdf); local **RapidOCR** (pip-only, bundled models) + **pypdfium2** scanned-PDF rasterisation; EasyOCR / Tesseract / PaddleOCR adapters; honest local fallback; secure storage; structured extraction; confidence; human review.
- **Speech/translation:** real offline **Whisper** (faster-whisper) transcription; real offline **NLLB-200 / Argos** translation; optional Azure/Google/OpenAI adapters; browser mic + TTS; human-interpreter fallback; audio retention off.
- **Background jobs:** Redis + Celery-compatible (optional; inline by default).
- **Packaging:** Docker + Docker Compose; `.env`; Alembic migrations; seed; tests; Windows PowerShell startup.

---

## Prerequisites

- **Windows 10/11.**
- **Python 3.11+** (python.org; add to PATH). Check: `python --version`.
- **Node.js 18+** (nodejs.org; includes npm). Check: `node --version`, `npm --version`.
- **Git** (optional).
- **Docker Desktop** (optional, for the PostgreSQL + Redis stack).
- Optional OCR: local `rapidocr-onnxruntime` + `pypdfium2` (recommended, no system binary), or **Tesseract** / **PaddleOCR** / **EasyOCR**.
- Optional local AI: **faster-whisper** (speech), **NLLB-200** or **Argos Translate** (translation). Installed by `scripts/setup-local-ai.ps1`; runs offline after the first model download.
- Optional external services: OpenAI / Anthropic key; Azure Speech; Google; ABDM sandbox creds; lab API creds; SMTP/IMAP. **All optional** — local engines and honest fallbacks work without them.

---

## Quick start (Windows, no Docker) — recommended

```powershell
# 1. extract the ZIP, then:
cd LIFEKEY

# 2. one command:
.\scripts\start.ps1
# or double-click start.bat
```

`scripts/start.ps1` will:
1. check prerequisites (Python/Node),
2. create `.env` from `.env.example`,
3. create a Python venv `.venv` + install backend deps,
4. `npm install` frontend,
5. generate a local `SECRET_KEY` if default,
6. run **Alembic migrations**,
7. **seed synthetic data**,
8. start **backend** `http://localhost:8000` and **frontend** `http://localhost:3000`.

Frontend API docs: `http://localhost:8000/docs`.

Flags: `.\scripts\start.ps1 -SkipInstall`, `-NoSeed`.

**Optional: enable real offline translation, speech and OCR (no API keys).** Run once after the app is installed:
```powershell
.\scripts\setup-local-ai.ps1
```
This installs RapidOCR + pypdfium2 (scanned images/PDFs), faster-whisper (speech) and NLLB-200 (translation). Models download once, then everything runs offline. Check **Settings → What actually works here** or `GET /api/v1/system/capabilities`.

### Opening the emergency QR code from a phone

Emergency QR codes contain an **absolute, phone-reachable URL** such as `http://192.168.29.244:3000/emergency?token=...` (never `localhost` - on a phone, localhost means the phone itself). The base address is chosen in this order:

1. `PUBLIC_BASE_URL` from `.env` (a pinned LAN address or tunnel URL),
2. the non-loopback origin you opened the page with,
3. this PC's auto-detected LAN IPv4 address + frontend port,
4. `FRONTEND_URL` / localhost as an honest fallback (the identity page and **Settings > Phone / QR links** warn when this happens).

**Same Wi-Fi (no tunnel):**
```powershell
# 1. keep the backend and frontend running
.\scripts\start.ps1

# 2. allow inbound TCP 3000 from the local subnet only (Administrator PowerShell)
.\scripts\allow-lan-firewall.ps1

# 3. optional check
.\scripts\allow-lan-firewall.ps1 -Status
```
Open `http://<this-pc-lan-ip>:3000/app/identity` on a phone connected to the same Wi-Fi and scan the QR shown there. The backend stays bound to `127.0.0.1:8000`; the Next.js frontend proxies `/api/*` to it server-side, so only the frontend port (3000) needs to be reachable. Windows Firewall blocks inbound connections by default, and some guest/office Wi-Fi networks enable client isolation - in that case use a phone hotspot or a tunnel.

**From another network / using a tunnel:** run Cloudflare Tunnel or ngrok against `http://localhost:3000` and set the public URL:
```dotenv
PUBLIC_BASE_URL=https://your-tunnel-host.example
```
Restart the backend after editing `.env`. You can also paste a temporary override under **Identity -> Phone cannot open the QR? Change the link address** (saved in that browser's localStorage); it does not change server config. Remove the firewall rule with `.\scripts\allow-lan-firewall.ps1 -Remove`.

Scanning the QR opens `/emergency?token=...`, which auto-checks the identifier and — if the patient left the **public emergency snapshot** on (default ON, patient-controlled on `/app/emergency`) — immediately shows a basic emergency snapshot for a bystander who knows neither the patient nor the PIN: name, patient code, blood group, allergies, current/recent medications, conditions, previous surgeries, emergency contact and warnings. Every snapshot view is logged; the QR image itself still contains only a secure identifier. The snapshot is deliberately narrower than the full emergency profile (no documents, labs, appointments or full history). The patient can turn it off so scanning shows nothing until the emergency PIN or a signed-in emergency professional is used. Opening the fuller restricted emergency profile still requires the PIN or a signed-in professional account plus a reason, expires after a short time, is audited and notifies the patient. Pasting the full QR link into the emergency form also works.

### Manual (no script)

```powershell
cd LIFEKEY
Copy-Item .env.example .env
python -m venv .venv
.\.venv\Scripts\pip.exe install -r backend\requirements.txt
# frontend
npm --prefix frontend install
# env
$env:PYTHONPATH = "$PWD\backend"
$env:DATABASE_URL = "sqlite:///$PWD\storage\lifekey.db"   # or postgresql+psycopg://...
# migrate + seed
.\.venv\Scripts\python.exe -m alembic -c migrations\alembic.ini upgrade head
.\.venv\Scripts\python.exe -m app.services.seed_cli
# backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
# frontend (new terminal)
npm --prefix frontend run dev
```

---

## Docker setup (PostgreSQL + Redis)

```powershell
cd LIFEKEY
Copy-Item .env.example .env     # edit POSTGRES_* / SECRET_KEY
docker compose up --build       # or .\scripts\start-docker.ps1
```

- DB: `localhost:5432`, Redis `:6379`, backend `:8000`, frontend `:3000`.
- Backend container runs `alembic upgrade head` + `app.services.seed_cli`.
- Docker Desktop must be running. Stop: `docker compose down`. Wipe data: `docker compose down -v` (destroys volumes!).

---

## Environment configuration

Copy `.env.example` → `.env`. **No secrets in source; nothing hardcoded.** Key vars:

- `DATABASE_URL` — `sqlite:///...` (default) or `postgresql+psycopg://user:pass@host:5432/db`.
- `SECRET_KEY` — strong random; `python -c "import secrets;print(secrets.token_urlsafe(48))"`.
- `APP_ENV=development` (seeds synthetic data) / `production`.
- `FRONTEND_URL`, `BACKEND_CORS_ORIGINS`, `PUBLIC_BASE_URL` - `PUBLIC_BASE_URL` is the phone-reachable address encoded in emergency QR codes/links (empty = auto-detect LAN IP; set a tunnel URL for remote access).
- `STORAGE_DIR`, `STORAGE_BACKEND=local|s3`, `STORAGE_ENCRYPTION_KEY` (valid Fernet key enables at-rest encryption; an invalid key is reported and uploads are blocked rather than stored unencrypted), `MAX_UPLOAD_BYTES`, `ALLOWED_UPLOAD_*`.
- `AI_PROVIDER=local|openai|anthropic|local_llm`, `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL`, `ANTHROPIC_API_KEY`, `LOCAL_LLM_BASE_URL`, `LOCAL_LLM_MODEL`, `EMBEDDING_PROVIDER`, `RAG_TOP_K`.
- `OCR_ENGINE=auto|rapidocr|easyocr|tesseract|paddle|local`, `TESSERACT_CMD`, `OCR_LANGUAGES`, `PDF_OCR_MAX_PAGES`.
- `SPEECH_PROVIDER=auto|faster_whisper_local|azure|openai`, `TRANSLATION_PROVIDER=auto|argos_local|nllb_local|azure|google|openai`, `WHISPER_MODEL`, `NLLB_MODEL`, `TRANSLATION_AUTO_DOWNLOAD_MODELS`, `TTS_PROVIDER`, `AZURE_SPEECH_KEY/REGION`, `AUDIO_RETENTION_DEFAULT`.
- `EMAIL_DELIVERY=outbox|smtp`, `SMTP_HOST/PORT/USER/PASSWORD/FROM`, `NOTIFY_EMAIL_ENABLED` (outbound email).
- `ABDM_PROVIDER=sandbox_mock`, `ABDM_*`, `LAB_PROVIDER=demo`, `EMAIL_PROVIDER=local_import`, `REDIS_URL`, `CELERY_BROKER_URL`.
- Frontend: by default the browser calls same-origin `/api/v1` and Next.js rewrites `/api/*` to `BACKEND_INTERNAL_URL` (default `http://127.0.0.1:8000`). Leave `NEXT_PUBLIC_API_URL` unset for phone/LAN/tunnel use; set `BACKEND_INTERNAL_URL` only if the backend runs elsewhere. Restart the frontend after changing `next.config.js`/env.

---

## Database

- **Migrations:** `python -m alembic -c migrations/alembic.ini upgrade head` (script `scripts/migrate.ps1`).
- `DATABASE_URL` selects backend. PostgreSQL recommended for production; SQLite fine for local. `database/schema.sql` reference; `database/README.md`.
- **Seed:** `python -m app.services.seed_cli` (script `scripts/seed.ps1`). Synthetic users + records + documents. Idempotent.
- **Persistence:** data lives in DB + `storage/files`; **not reset on restart**. Tests verify.

---

## Demo accounts (synthetic data only)

All passwords: **`LifekeyDemo123!`** (seeded in development).

| Role | Email |
|---|---|
| Patient | `patient@lifekey.demo` (Ananya Sharma, synthetic) |
| Doctor | `doctor@lifekey.demo` (Dr. Rajesh Kumar, synthetic) |
| Family member | `family@lifekey.demo` |
| Caregiver | `caregiver@lifekey.demo` |
| Emergency medical | `emergency@lifekey.demo` |
| Administrator | `admin@lifekey.demo` |

Demo patient has synthetic allergies (penicillin), conditions (hypertension, type-2 diabetes), medications (metformin, amlodipine), HbA1c series, events, a seeded conflict, generated synthetic PDFs, emergency QR, an emergency PIN for break-glass demos (synthetic demo PIN: **`4826`**; change or remove it from **Emergency** as the patient), and consents (doctor/family/caregiver).

### Demo workflow
1. Login patient → **Smart scan** upload a synthetic PDF/image → review extracted facts → confirm.
2. **Timeline** shows generated events; **provenance**; **conflicts** queue → resolve.
3. **Ask AI** "What medications are recorded?" → grounded answer + citations.
4. **Consultation** → pick languages → consent → type/translate turns → draft + confirm summary.
5. **Sharing** → grant doctor/family/caregiver; revoke. **Audit** history. **Emergency QR**.
6. Login doctor (granted) → patient history → brief → add note/prescription → quick share.
7. **Emergency access** (`/emergency`, linked from the landing page) — logged, time-limited (15 min), revocable by the patient, and notified to the patient. Works even when the QR link is unavailable:
   - **Bystander scan (no account, no PIN):** scanning the patient's active QR opens the patient-controlled **public emergency snapshot** (default ON; can be toggled off on `/app/emergency`): name, patient code, blood group, allergies, current/recent medications, conditions, previous surgeries, emergency contact and warnings. Every view is recorded in the patient's audit history. The printed patient code alone is not accepted for this snapshot, and revoked/regenerated QR tokens stop working immediately.
   - **No account (break-glass, fuller profile):** responder enters the patient's **QR link** *or* the **patient code printed on their emergency card** (`LK-…`), plus the patient's personal **emergency PIN** (set by the patient on `/app/emergency`; synthetic demo PIN `4826`), their name, organisation (optional), a reason and an attestation. QR/code alone never opens this fuller profile; 5 wrong PINs lock PIN access for 15 min; attempts are audited.
   - **Signed-in emergency professional / doctor / admin:** sign in on the same page (or log in with `emergency@lifekey.demo`), then scan/paste the QR token or patient code, **or use "Find the patient"** to search by registered phone number, patient code, or full name + date of birth. The search returns identity confirmation only (no medical data), is recorded in the matched patient's audit history, and access still needs a reasoned request. Patient/family/caregiver accounts are refused with no data shown.
   - **Offline fallback:** the patient can download a printable **emergency card** (PDF) from `/app/emergency` — it carries the restricted minimum-necessary emergency info and the patient code, and works with no app or internet; if the QR can't be scanned, the responder types the patient code + emergency PIN instead. If there is no QR, no card, no PIN and no LIFEKEY emergency account, LIFEKEY cannot safely identify the patient — call local emergency services.
8. **Export** JSON/CSV/FHIR/PDF.

---

## Configuring AI APIs (optional)

Default `AI_PROVIDER=local` = deterministic, offline, **no fabrication**; generative answers degrade to grounded retrieval. To enable a model:
```
AI_PROVIDER=openai
OPENAI_API_KEY=...           # secret, in .env only
OPENAI_MODEL=gpt-4o-mini
# or AI_PROVIDER=anthropic + ANTHROPIC_API_KEY
# or a local Ollama model (no API key / no cloud):
AI_PROVIDER=local_llm
LOCAL_LLM_BASE_URL=http://127.0.0.1:11434/v1
LOCAL_LLM_MODEL=llama3:latest
```
Honest provider status: `GET /api/v1/ai/status` and **Settings > What actually works here**. `local` = deterministic grounded retrieval (no generative model); `local_llm` is reported `real_local` only when the local server is reachable, and answers fall back to local grounded retrieval with a clear note if it goes down. Generative answers are still restricted to retrieved evidence, never diagnosis/prescribing.

## Real local engines (recommended; no API keys)

Everything below runs on your machine. First model download needs internet; afterwards it works offline.

```powershell
# OCR (RapidOCR, models bundled) + Whisper speech + NLLB-200 translation
.\scripts\setup-local-ai.ps1

# or choose a lighter translation option (per-pair models):
.\scripts\setup-local-ai.ps1 -Translation argos -Languages en,te,hi

# skip parts you don't need:
.\scripts\setup-local-ai.ps1 -SkipOcr -SkipSpeech -Translation none
```

- **Translation:** `TRANSLATION_PROVIDER=auto` uses Argos/NLLB locally, then cloud credentials if present. If none is available it returns the **original text unchanged** with `provider="unavailable"` (never a fake translation).
- **Speech:** `SPEECH_PROVIDER=auto` uses offline Whisper; the UI also supports the browser Web Speech API and an "Upload audio" path that calls `POST /api/v1/consultations/transcribe` (in-memory, not retained, consent required).
- **OCR:** `OCR_ENGINE=auto` uses RapidOCR for images and rasterises scanned PDFs with pypdfium2. If no engine exists, no text is invented; the document is flagged `needs_review`.
- **Status:** `GET /api/v1/system/capabilities` (also shown in **Settings**) reports `real_local` / `configured` / `demo` / `unavailable` for every subsystem, with remediation text. **ABDM stays `demo`** unless NHA credentials, callbacks and FHIR encryption are actually configured; even then this build reports `configured` without claiming connectivity is verified. A `custom` lab provider likewise reports `unavailable` unless both `LAB_API_BASE_URL` and `LAB_API_KEY` are set (manual lab records/uploads remain real local data). Storage encryption reports `unavailable` when `STORAGE_ENCRYPTION_KEY` is malformed instead of silently storing plaintext.

## Configuring OCR
`OCR_ENGINE=auto`. Embedded-PDF text always works. Images and scanned PDFs use **RapidOCR** (install with `backend/requirements-local-ai.txt`), then EasyOCR, Tesseract (`pytesseract` + binary) or PaddleOCR. Without an engine, images are **not** fabricated; they're flagged `needs_review`. Engine + confidence are recorded per document.

## Configuring speech & translation
`SPEECH_PROVIDER=auto` / `TRANSLATION_PROVIDER=auto` prefer real **offline** engines (Whisper, NLLB-200/Argos), then configured cloud providers (**Azure Speech**, **Google Translate**, **OpenAI**). `local_simulation` is only used when explicitly selected; it is labelled as **not a real translation**. The consultation UI shows the effective engines, keeps the original transcript separate, requires explicit consent, and never invents medication names or dosages. Status: `GET /api/v1/consultations/provider-status`. Type in the language's own script (e.g. తెలుగు, हिन्दी) or use the mic / **Upload audio** — romanized text such as "naaku thala noppi" is flagged **uncertain** with an explanation instead of being echoed back as if it were translated. **Human interpreter fallback** for critical communication. Languages: te, hi, ur, en, ta, kn, ml, bn, +more.

**Speed & memory:** NLLB runs in an isolated worker process so its PyTorch memory is returned to the OS when idle. With `LOCAL_MODEL_WARMUP=true` it preloads at startup except when `AI_PROVIDER=local_llm` (then it loads on first translation and is stopped before an LLM chat). On 16 GB machines the backend automatically unloads a loopback Ollama model before loading NLLB/Whisper, and stops the NLLB worker before a local LLM call, so the engines run sequentially without running out of RAM. First translation/LLM call on CPU can take ~30–90 s; later calls are faster while the model stays loaded.

**Consultation Memory Mode (plain-language draft):** "Generate draft summary" writes the summary in **simple words in the patient's consultation language** (Telugu, Hindi, Urdu, Tamil, Kannada, Malayalam, Bengali, English) using the patient's own words and the stored translation of the doctor's statements. Headings and the "not a diagnosis" note are localised; an English version is available for clinicians/sharing, and the raw structured JSON is hidden under a collapsible "Technical details" section for developers. Nothing is stored in medical memory until the patient confirms; an optional correction note is saved with it.

## Integrations (honest)
- **ABDM/ABHA (optional connector, not the core):** `ABDM_PROVIDER=sandbox_mock` default = **synthetic sandbox mock; NOT real ABDM connectivity**. No LIFEKEY feature requires ABDM/ABHA. Consent-based discovery + FHIR-compatible structures are adapter seams. Real adapter `abdm_sandbox`/`abdm_production` requires `ABDM_CLIENT_ID/SECRET` + live env; honest error otherwise, and even configured credentials are not claimed verified.
- **Email-to-LIFEKEY:** local import (`.pdf/.jpg/.png` attachments); `EmailProvider` adapter; **no Gmail access without credentials + authorisation**.
- **Hospital portal import:** import downloaded docs; **no scraping / no auth bypass**.
- **Diagnostic lab:** `LabProvider` interface; `demo` synthetic provider; `custom` authorised API adapter.
- **Doctor Quick Share;** **FHIR export;** optional demo **ABDM consent** endpoint (synthetic only, not real ABDM).

---

## Running tests

```powershell
.\scripts\run-tests.ps1
# or
.\.venv\Scripts\python.exe -m pytest tests -q
# frontend typecheck/build
npm --prefix frontend run typecheck
npm --prefix frontend run build
# migrations check
.\.venv\Scripts\python.exe -m alembic -c migrations\alembic.ini upgrade head
```

Coverage (backend, `tests/backend/`): registration, login, auth, **RBAC**, patient access, **doctor**, **family**, **caregiver**, **emergency QR workflow**, **access expiry**, **revocation**, **document uploads**, **OCR**, **structured extraction**, **timeline**, **duplicate detection**, **conflict detection**, **provenance**, **AI retrieval (RAG)**, **consent**, **consultation workflow**, **data persistence**. Tests run on an isolated temp DB; no real data.

---

## Security & privacy (honest status)

**Built-in:** bcrypt password hashing; **JWT access + refresh tokens (rotation + revocation + logout; refresh hashed at rest)**; secure random tokens; **RBAC + resource-level authorisation (backend-enforced)**; consent checks; admins **not** auto-granted medical access; secure QR (identifier only); time-limited emergency sessions; revocation; **rate limiting**; input validation (Pydantic); file type/size/content validation; secure access-controlled file storage; **audit logging**; safe error messages; security headers; no secrets in source; data retention + deletion; honest non-fabrication.

**Production-ready vs. needs hardening (local academic demo):** encryption-in-transit requires HTTPS/TLS at deployment (not forced here; use a tunnel/HTTPS proxy for remote phone access rather than exposing port 3000 publicly); at-rest encryption for local files is implemented (Fernet) when a valid `STORAGE_ENCRYPTION_KEY` is configured - key custody/rotation remains an operational task, and files stored before enabling it remain unencrypted; rate limiter is in-memory (use Redis in prod); no automated PHI log scrubbing; no formal penetration test; **NOT HIPAA/GDPR/ABDM-certified**; no real ABDM; no real clinical validation. **We do not claim regulatory compliance.** See `docs/SECURITY.md` and `docs/DEPLOYMENT.md` (publishing checklist + honest compliance).

---

## Implementation status (honest)

| Area | Status |
|---|---|
| Registration/login/JWT/RBAC | ✅ working + tested |
| Patient/doctor/family/caregiver/emergency/admin roles | ✅ working + tested |
| Patient-owned identity + secure QR | ✅ |
| Emergency access (time-limited, logged, notify, revoke, rate-limit, regeneration, expiry, connectivity note) | ✅ working + tested |
| Consent grant/revoke, record-level, temporary links, expiry, audit, notifications | ✅ working + tested |
| Document upload (PDF/JPG/PNG), validation, secure storage, original preserved | ✅ |
| OCR (PDF text; local RapidOCR + scanned-PDF rasterisation; EasyOCR/Tesseract/Paddle adapters; honest fallback) | ✅ real local OCR + tested fallback |
| Classification + structured extraction + confidence | ✅ |
| Human verification of facts | ✅ |
| Longitudinal timeline + medication/condition/allergy/lab/consultation/surgery/hospitalization history | ✅ |
| Medical knowledge graph (relational) | ✅ |
| Integrity engine (duplicates, conflicts, unit/name/dosage/date inconsistency, missing/unreadable/uncertain) + resolution queue, originals preserved | ✅ + tested |
| Provenance (source, doc, dates, supplier, verifier, status, confidence, evidence, labels, related) | ✅ + tested |
| RAG medical-history Q&A + citations + not-documented + no diagnosis + persistence | ✅ + tested |
| Multilingual consultation (8+ langs, original+translation, speaker/turns, consent, voice opt, interpreter fallback) + WebSocket | ✅ real offline translation + speech (or configured cloud) |
| System capability report (`/system/capabilities`) + Settings UI | ✅ real_local/configured/demo/unavailable |
| Password reset (email link, single-use token, session revocation) | ✅ SMTP or local outbox |
| Consultation Memory Mode (plain-language draft in patient's language + English; review+confirm; patient vs doctor) | ✅ + tested |
| Consultation context brief + share selection + PDF | ✅ + tested |
| Completeness Index (documentation, not health) + historical comparison | ✅ |
| Doctor features (patients, history, brief, notes, prescriptions, observations, summary review, quick share, medical history sharing) | ✅ |
| Family/caregiver (invite, scope, revoke, linked patients, meds/appointments) | ✅ + tested |
| Notifications + audit history | ✅ |
| Export JSON/CSV/FHIR/PDF + deletion request | ✅ |
| Email ingestion adapter + local import | ✅ adapter + local mode |
| Optional ABDM/ABHA adapter seam + FHIR export + sandbox mock | ✅ optional connector seam; **not real ABDM, not required** |
| Patient-owned positioning (vs ABDM/ABHA portal) | ✅ `/why-lifekey` + in-app/connector labels (landing page kept concise) |
| Diagnostic lab adapter + synthetic demo | ✅ adapter |
| Background jobs (Redis/Celery-compatible) | ⚙️ optional; inline by default |
| S3 object storage adapter | ⚙️ local default; adapter seam |
| pgvector semantic embeddings | ⚙️ optional; local embeddings default |
| Local model (Ollama/OpenAI-compatible) | ✅ adapter + honest reachability status; falls back to grounded retrieval when server is down |
| **Not medical advice / not a medical device / no regulatory claims** | ⚠️ explicit |

---

## Project structure

```
LIFEKEY/
  frontend/                 Next.js app (app router, TS, Tailwind)
  backend/                  FastAPI app
    app/
      core/                 config, db, security, rbac, audit, ratelimit
      models/               SQLAlchemy schema
      schemas/              Pydantic
      api/routers/          REST + WebSocket
      services/             auth, documents, integrity, provenance, memory, emergency, consent,
                            consultation, brief, completeness, export, notifications, seed
      ai/                   provider, local fallback, RAG, embeddings
      document_processing/  OCR, classifier, extractor, secure storage
      speech/               languages, translation, STT/TTS adapters
      integrations/         ABDM, FHIR, lab, email
  ai-services/              docs + config (impl in backend/app/ai)
  document-processing/      docs (impl in backend/app/document_processing)
  speech-services/          docs (impl in backend/app/speech)
  database/                 schema.sql + notes
  migrations/               Alembic
  storage/                  local files (git-ignored)
  tests/                    pytest suite (+ frontend notes)
  scripts/                  Windows PowerShell: start, start-docker, migrate, seed, run-tests
  docs/                     SECURITY, ARCHITECTURE, etc.
  docker-compose.yml
  .env.example
  README.md  LICENSE  .gitignore
  start.bat
```

---

## Troubleshooting (Windows)

- **`python`/`node` not found:** add to PATH; reopen terminal. `where.exe python`, `node --version`.
- **Execution policy:** `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, or run `PowerShell -ExecutionPolicy Bypass -File .\scripts\start.ps1`.
- **Port in use:** backend 8000 / frontend 3000 — stop other apps; `Stop-Process -Name node/python -Force`.
- **`psycopg` missing for PostgreSQL:** `pip install psycopg[binary]`, or use SQLite `DATABASE_URL=sqlite:///...`.
- **Migrations:** run `scripts\migrate.ps1`; check `DATABASE_URL`; for PostgreSQL ensure DB is up + reachable. `alembic ... upgrade head`.
- **Docker:** start Docker Desktop; `docker compose down -v` to reset; check `docker ps`.
- **OCR not extracting scanned images:** run `.\scripts\setup-local-ai.ps1` (RapidOCR + pypdfium2, no system binary), or install Tesseract + `pytesseract`; unclear text stays `requires_review`.
- **AI not generative:** `AI_PROVIDER=local` is deterministic local grounded mode (no model). For local generative drafting set `AI_PROVIDER=local_llm`, `LOCAL_LLM_BASE_URL=http://127.0.0.1:11434/v1`, `LOCAL_LLM_MODEL=llama3:latest` and keep Ollama running (`ollama serve`), or set `OPENAI_API_KEY` + `AI_PROVIDER=openai`. If the model server is down, Settings reports `unavailable` and answers fall back honestly to grounded retrieval. The first load of a local CPU model can take a minute; later answers are faster. On 16 GB machines NLLB/Whisper share RAM with Ollama by unloading the idle one automatically, so switching between translation/transcription and AI chat may trigger a cold reload (allow up to 5 minutes for the first call; the UI proxy timeout is 300 s).
- **Translation/speech says "unavailable":** install the local extra (`.\scripts\setup-local-ai.ps1`) or configure a provider. The app deliberately does **not** fake translations.
- **First transcription/translation is slow:** the local model downloads once; subsequent requests are offline. Pre-download with `scripts/setup-local-ai.ps1`.
- **You see "Failed to fetch" or a server error:** start with `scripts\start.ps1` and read `storage\logs\backend.err.log` / `frontend.err.log`. The browser hides a 500 behind "Failed to fetch" only when the backend is unreachable; server errors now show their message. Slow first-time model loading no longer blocks other requests.
- **Password-reset email not received:** `EMAIL_DELIVERY=outbox` writes files to `storage/outbox`; set `EMAIL_DELIVERY=smtp` + SMTP credentials for real delivery.
- **Frontend can't reach backend:** the browser uses same-origin `/api/v1`, proxied by Next.js to `BACKEND_INTERNAL_URL` (default `http://127.0.0.1:8000`). Confirm the backend is running, then restart the frontend after changing `next.config.js`/env. If you explicitly set `NEXT_PUBLIC_API_URL` for a different host, configure `BACKEND_CORS_ORIGINS` too. Calling the backend directly from a phone requires binding/proxying it, which the default same-origin proxy avoids.
- **Emergency QR opens localhost / shows nothing / phone cannot connect:** the identity page now encodes a LAN/tunnel address, not localhost. Keep frontend and backend running, run `.\scripts\allow-lan-firewall.ps1` from an Administrator PowerShell (allows inbound TCP 3000 from the local subnet only), and ensure the phone is on the same Wi-Fi (guest/office Wi-Fi may isolate clients). For other networks use a tunnel and set `PUBLIC_BASE_URL=https://...` in `.env`, then restart the backend. A per-browser override is under **Identity -> Phone cannot open the QR?**. Check the current address in **Settings > Phone / QR links** or `GET /api/v1/system/capabilities` (`public_url`).
- **Long paths:** keep project short path; enable Windows long paths.
- **OneDrive sync:** if odd issues, move project to a non-synced folder (e.g. `C:\Projects\LIFEKEY`). If `next dev` stops with `EINVAL ... readlink ...\.next\package.json` (OneDrive placeholder files), delete `frontend\.next` (`Remove-Item -Recurse -Force frontend\.next`) and start the frontend again.

---

## Known limitations

Real local OCR, speech-to-text and translation work offline after a one-time model download; self-hosted generative answers work via Ollama/OpenAI-compatible `local_llm` and are honestly reported reachable/unavailable. **ABDM/ABHA remains a clearly-labelled synthetic sandbox by default** because real ABDM needs NHA HIU/HIP registration, credentials, callbacks and FHIR encryption; even configured credentials are not claimed verified. Email delivery remains a local outbox until real SMTP credentials are supplied; the synthetic `demo` lab provider is not connected to any lab (manual lab records/uploads are real). Phone QR access requires same-Wi-Fi reachability (firewall rule + no client isolation) or a tunnel/public URL; `localhost` is never usable from a phone. No real clinical validation; no real-time multi-server collab; in-memory rate limit by default; optional Redis/Celery not required; PDF summaries simple; not regulatory compliant. See `docs/`. 



