# LIFEKEY

**Patient-owned, AI-powered lifelong medical memory platform.** Collects, processes, organises, validates and connects a person's medical history; enables authorised healthcare professionals, family members and caregivers under patient-controlled permissions; multilingual consultation assistant; emergency access; provenance + conflict resolution; interoperable (FHIR / ABDM-sandbox).

> ⚠️ **LIFEKEY is a demonstration / educational application.** It is **NOT medical advice, NOT a medical device, and NOT regulatory-compliant out of the box.** All bundled data is **synthetic**. No real patient data. "Not documented" ≠ "does not exist". Nothing is claimed verified unless a human/provider verified it.

---

## Stack

- **Frontend:** Next.js 14 (App Router), React 18, TypeScript, Tailwind CSS, accessible reusable components.
- **Backend:** Python 3.11, FastAPI, REST + WebSockets.
- **Database:** PostgreSQL (SQLAlchemy 2.0 + Alembic); **SQLite** zero-dependency local default (persists across restarts); pgvector optional.
- **AI:** configurable LLM provider (`local` deterministic fallback / OpenAI-compatible / Anthropic / local LLM); RAG with semantic + keyword retrieval; citations; no fabrication; no diagnosis.
- **OCR/doc processing:** PDF text extraction (pypdf); Tesseract adapter; PaddleOCR adapter; honest local fallback; secure storage; structured extraction; confidence; human review.
- **Speech/translation:** pluggable providers; honest `local_simulation`; browser mic + TTS; human-interpreter fallback; audio retention off.
- **Background jobs:** Redis + Celery-compatible (optional; inline by default).
- **Packaging:** Docker + Docker Compose; `.env`; Alembic migrations; seed; tests; Windows PowerShell startup.

---

## Prerequisites

- **Windows 10/11.**
- **Python 3.11+** (python.org; add to PATH). Check: `python --version`.
- **Node.js 18+** (nodejs.org; includes npm). Check: `node --version`, `npm --version`.
- **Git** (optional).
- **Docker Desktop** (optional, for the PostgreSQL + Redis stack).
- Optional OCR: **Tesseract** binary; `pytesseract`; **PaddleOCR**.
- Optional external services: OpenAI / Anthropic key; Azure Speech; Google; ABDM sandbox creds; lab API creds; SMTP/IMAP. **All optional** — local fallbacks work without them.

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
- `STORAGE_DIR`, `STORAGE_BACKEND=local|s3`, `MAX_UPLOAD_BYTES`, `ALLOWED_UPLOAD_*`.
- `AI_PROVIDER`, `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL`, `ANTHROPIC_API_KEY`, `LOCAL_LLM_BASE_URL`, `EMBEDDING_PROVIDER`, `RAG_TOP_K`.
- `OCR_ENGINE=auto|tesseract|paddle|local`, `TESSERACT_CMD`, `OCR_LANGUAGES`.
- `SPEECH_PROVIDER`, `TRANSLATION_PROVIDER`, `TTS_PROVIDER`, `AZURE_SPEECH_KEY/REGION`, `AUDIO_RETENTION_DEFAULT`.
- `ABDM_PROVIDER=sandbox_mock`, `ABDM_*`, `LAB_PROVIDER=demo`, `EMAIL_PROVIDER=local_import`, `REDIS_URL`, `CELERY_BROKER_URL`.
- Frontend: `NEXT_PUBLIC_API_URL=http://localhost:8000` (`frontend/.env` or `.env.local`).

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

Demo patient has synthetic allergies (penicillin), conditions (hypertension, type-2 diabetes), medications (metformin, amlodipine), HbA1c series, events, a seeded conflict, generated synthetic PDFs, emergency QR, and consents (doctor/family/caregiver).

### Demo workflow
1. Login patient → **Smart scan** upload a synthetic PDF/image → review extracted facts → confirm.
2. **Timeline** shows generated events; **provenance**; **conflicts** queue → resolve.
3. **Ask AI** "What medications are recorded?" → grounded answer + citations.
4. **Consultation** → pick languages → consent → type/translate turns → draft + confirm summary.
5. **Sharing** → grant doctor/family/caregiver; revoke. **Audit** history. **Emergency QR**.
6. Login doctor (granted) → patient history → brief → add note/prescription → quick share.
7. Login emergency → scan/paste QR token → reason → time-limited emergency profile.
8. **Export** JSON/CSV/FHIR/PDF.

---

## Configuring AI APIs (optional)

Default `AI_PROVIDER=local` = deterministic, offline, **no fabrication**; generative answers degrade to grounded retrieval. To enable a model:
```
AI_PROVIDER=openai
OPENAI_API_KEY=...           # secret, in .env only
OPENAI_MODEL=gpt-4o-mini
# or AI_PROVIDER=anthropic + ANTHROPIC_API_KEY
# or AI_PROVIDER=local_llm + LOCAL_LLM_BASE_URL=http://localhost:11434/v1 (Ollama)
```
Honest provider status: `GET /api/v1/ai/status`. Without a key, AI runs in local grounded mode.

## Configuring OCR
`OCR_ENGINE=auto`. Embedded-PDF text always works. For scanned images: install **Tesseract** + `pytesseract`, or `paddleocr`. Without an engine, images are **not** fabricated; they're flagged `needs_review`. Engine recorded per document.

## Configuring speech & translation
`SPEECH_PROVIDER` / `TRANSLATION_PROVIDER` / `TTS_PROVIDER`. Default `local_simulation` = **honest text simulation; no live transcription/translation claimed**. Pluggable **Azure Speech** / **Google** / **OpenAI** adapters require credentials. Browser mic + `speechSynthesis` used client-side. Status: `GET /api/v1/consultations/provider-status`. **Human interpreter fallback** for critical communication. Languages: te, hi, ur, en, ta, kn, ml, bn, +more.

## Integrations (honest)
- **ABDM/ABHA:** `ABDM_PROVIDER=sandbox_mock` default = **synthetic sandbox mock; NOT real ABDM connectivity**. Consent-based discovery + FHIR-compatible structures. Real adapter `abdm_sandbox`/`abdm_production` requires `ABDM_CLIENT_ID/SECRET` + live env; honest error otherwise.
- **Email-to-LIFEKEY:** local import (`.pdf/.jpg/.png` attachments); `EmailProvider` adapter; **no Gmail access without credentials + authorisation**.
- **Hospital portal import:** import downloaded docs; **no scraping / no auth bypass**.
- **Diagnostic lab:** `LabProvider` interface; `demo` synthetic provider; `custom` authorised API adapter.
- **Doctor Quick Share;** **FHIR export;** **ABDM consent.**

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

**Production-ready vs. needs hardening (local academic demo):** encryption-in-transit requires HTTPS/TLS at deployment (not forced here); at-rest encryption for local files is adapter-stub (`STORAGE_ENCRYPTION_KEY`); rate limiter is in-memory (use Redis in prod); no automated PHI log scrubbing; no formal penetration test; **NOT HIPAA/GDPR/ABDM-certified**; no real ABDM; no real clinical validation. **We do not claim regulatory compliance.** See `docs/SECURITY.md + **`docs/DEPLOYMENT.md`** (publish internet; production checklist + honest compliance)`.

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
| OCR (PDF text; Tesseract/Paddle adapters; honest local fallback) | ✅ (fallback active when no engine) |
| Classification + structured extraction + confidence | ✅ |
| Human verification of facts | ✅ |
| Longitudinal timeline + medication/condition/allergy/lab/consultation/surgery/hospitalization history | ✅ |
| Medical knowledge graph (relational) | ✅ |
| Integrity engine (duplicates, conflicts, unit/name/dosage/date inconsistency, missing/unreadable/uncertain) + resolution queue, originals preserved | ✅ + tested |
| Provenance (source, doc, dates, supplier, verifier, status, confidence, evidence, labels, related) | ✅ + tested |
| RAG medical-history Q&A + citations + not-documented + no diagnosis + persistence | ✅ + tested |
| Multilingual consultation (8+ langs, original+translation, speaker/turns, consent, voice opt, simulation, interpreter fallback) + WebSocket | ✅ (simulation; real providers adapter) |
| Consultation Memory Mode (structured draft; review+confirm; patient vs doctor) | ✅ + tested |
| Consultation context brief + share selection + PDF | ✅ + tested |
| Completeness Index (documentation, not health) + historical comparison | ✅ |
| Doctor features (patients, history, brief, notes, prescriptions, observations, summary review, quick share, medical history sharing) | ✅ |
| Family/caregiver (invite, scope, revoke, linked patients, meds/appointments) | ✅ + tested |
| Notifications + audit history | ✅ |
| Export JSON/CSV/FHIR/PDF + deletion request | ✅ |
| Email ingestion adapter + local import | ✅ adapter + local mode |
| ABDM/ABHA adapter + FHIR + sandbox mock | ✅ adapter; **not real ABDM** |
| Diagnostic lab adapter + synthetic demo | ✅ adapter |
| Background jobs (Redis/Celery-compatible) | ⚙️ optional; inline by default |
| S3 object storage adapter | ⚙️ local default; adapter seam |
| pgvector semantic embeddings | ⚙️ optional; local embeddings default |
| Local model (Ollama) | ⚙️ adapter; needs local server |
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
- **OCR not extracting scanned images:** install Tesseract + `pytesseract`, set `TESSERACT_CMD`, or provide text-based PDF; unclear text stays `requires_review`.
- **AI not generative:** no key configured → honest local grounded mode; set `OPENAI_API_KEY` + `AI_PROVIDER=openai`.
- **Speech/translation simulation:** no provider → simulation mode; originals shown; human interpreter recommended.
- **Frontend can't reach backend:** `NEXT_PUBLIC_API_URL=http://localhost:8000`; backend CORS `BACKEND_CORS_ORIGINS`.
- **Long paths:** keep project short path; enable Windows long paths.
- **OneDrive sync:** if odd issues, move project to a non-synced folder (e.g. `C:\Projects\LIFEKEY`).

---

## Known limitations

Synthetic demo data; no real clinical validation; no real OCR engine bundled (optional adapters); local simulation for speech/translation without providers; no real ABDM/lab/email integration without credentials; no real-time multi-server collab; in-memory rate limit; optional Redis/Celery not required; PDF summaries simple; not regulatory compliant. See `docs/`. 



