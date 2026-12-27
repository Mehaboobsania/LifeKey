# Publishing LIFEKEY to the internet — real-world readiness (honest)

LIFEKEY *can* be published, but **a working demo app is not a medical-grade public service**. Read §6 compliance before processing any real data. Never upload real patient data until §6 is satisfied. No real PHI in this synthetic build.

## 1. Host + domain + TLS
- Host: any VPS/cloud running Docker, or PaaS (Render/Railway/Fly) + managed Postgres + S3.
- Domain + DNS for `https://your-domain` + `https://api.your-domain`.
- **HTTPS/TLS** (Caddy auto-certs in `deploy/Caddyfile`, or platform TLS). HTTPS required.

## 2. Production environment (secrets in vault; never commit)
```ini
APP_ENV=production
SECRET_KEY=<random 48+>
DATABASE_URL=postgresql+psycopg://...
STORAGE_ENCRYPTION_KEY=<Fernet key>
REDIS_URL=redis://...
CELERY_BROKER_URL=redis://...
ENABLE_BACKGROUND_JOBS=true
BACKEND_CORS_ORIGINS=https://your-domain
FRONTEND_URL=https://your-domain
# Phone-reachable base for emergency QR codes/links (in local dev leave empty to auto-detect LAN IPv4):
PUBLIC_BASE_URL=https://your-domain
PUBLIC_FRONTEND_DOMAIN=your-domain
PUBLIC_API_DOMAIN=api.your-domain
PUBLIC_FRONTEND_URL=https://your-domain
PUBLIC_API_URL=https://api.your-domain
PUBLIC_ORIGINS=https://your-domain
# Real local engines (offline) or cloud providers:
TRANSLATION_PROVIDER=auto
SPEECH_PROVIDER=auto
OCR_ENGINE=auto
# Outbound email (password reset, notifications):
EMAIL_DELIVERY=smtp
SMTP_HOST=smtp.your-provider
SMTP_PORT=587
SMTP_USER=...
SMTP_PASSWORD=...
SMTP_FROM=LIFEKEY <no-reply@your-domain>
NOTIFY_EMAIL_ENABLED=true
```
`NEXT_PUBLIC_API_URL=https://api.your-domain`.

## 3. Deploy with Docker
```bash
cp .env.example .env   # fill production; DO NOT commit
docker compose -f docker-compose.yml -f docker-compose.production.yml up --build -d
```
Production overlay: no synthetic seed; not exposed DB/Redis; **migrations run**; **Caddy TLS**.

### Real local engines in the container
The backend image installs the base requirements only. To use offline OCR / Whisper / NLLB inside Docker, install `backend/requirements-local-ai.txt` in the image (add a `RUN pip install -r requirements-local-ai.txt` layer) and mount a model cache volume, or point the providers at cloud credentials. Models are downloaded once; afterwards inference is offline. Check the result at `GET /api/v1/system/capabilities`.

## 4. First administrator (secure bootstrap; NO public admin registration in production)
```bash
docker compose exec backend python -m app.services.admin_cli create-admin \
  --email you@org --password '<strong>' --name 'You'
```
**Verify privileged users** (doctor/emergency; created **inactive** in production):
```bash
docker compose exec backend python -m app.services.admin_cli verify-user --email doctor@org
docker compose exec backend python -m app.services.admin_cli list-pending
```

## 5. Real providers + verification
Local engines (recommended, no keys): `.\scripts\setup-local-ai.ps1` installs RapidOCR + pypdfium2 (OCR), faster-whisper (speech) and NLLB-200 or Argos (translation). After the one-time download they work offline. Then **verify** each subsystem rather than assuming:
```bash
curl -s https://api.your-domain/api/v1/system/capabilities | jq
```
Expect `ocr.status=real_local`, `speech.status=real_local`, `translation.status=real_local`, and `public_url.phone_reachable=true` (with `PUBLIC_BASE_URL` or a detected LAN address). A malformed `STORAGE_ENCRYPTION_KEY` must report `storage.status=unavailable`, never a fake enabled status; `AI_PROVIDER=local_llm` is `real_local` only when the local model server actually responds. On a 16 GB CPU host, NLLB runs in an isolated worker process and is stopped before a local Ollama LLM call; a loopback Ollama model is unloaded before NLLB/Whisper loads when available RAM/commit is low. Switching engines therefore cold-loads the next model (allow up to 5 minutes; `frontend/next.config.js` sets `experimental.proxyTimeout=300000` for the dev proxy). External AI/OCR/speech/translation providers (OpenAI/Anthropic/Azure/Google) are optional and require contracts + BAAs + data-residency review. **ABDM stays `demo`** until NHA HIU/HIP registration, `ABDM_CLIENT_ID/SECRET`, callbacks, consent artefacts and FHIR encryption are implemented and tested; do not describe it as connected before that.

### Email delivery
`EMAIL_DELIVERY=outbox` (default) writes files to `storage/outbox` and is **not** delivery. For real password reset and notifications set `EMAIL_DELIVERY=smtp` plus `SMTP_*` and verify with `/auth/forgot-password`. Never return reset tokens in production.

## 6. Public internet for ANYONE using real data — must NOT skip
LIFEKEY as shipped is a **demonstration / educational** app, **not** a medical device or certified healthcare product. To serve real users with real data you must, for your jurisdiction:

### Regulatory + legal
- **Medical device** classification + clearance if diagnosing/treating/monitoring or influencing clinical decisions. (Currently explicitly **no diagnosis/prescribing**; keep it that way unless validated.)
- **Health data law:** HIPAA (+BAA) US · GDPR (+DPIA + processor + transfer) EU · **India DPDP** + health + **ABDM** requirements · regional.
- **Consent + lawful basis + purpose limitation + retention/deletion + subject rights + breach reporting + audit + access controls.**
- **Privacy Policy + Terms** — replace `/legal` templates with counsel-reviewed policies.
- **Clinical validation + safety + human-in-loop + human interpreter**; professional verification for doctor/emergency/admin; organizational policies.

### Security hardening
CSRF if cookies; secure session store + revocation + MFA + SSO + password reset verified + email verification + rate-limit shared + CSP nonce + lockout + WAF + secrets + key rotation + **PHI-safe logging** + encrypted backups + **pentest** + WCAG audit + incident response + data residency + supply-chain scanning.

### Operations
Backups + restore test + monitoring + SLOs + on-call + incident + retention + deletion + key recovery + admin audit review.

**Bottom line:** technical real-world deployment (PostgreSQL + HTTPS + secrets + restricted registration + real local providers + hardening + migrations + no synthetic + admin verification + legal pages + capability report) is provided; **regulatory + clinical + legal + security + professional certification cannot be added by code alone.**
