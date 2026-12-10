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
PUBLIC_FRONTEND_DOMAIN=your-domain
PUBLIC_API_DOMAIN=api.your-domain
PUBLIC_FRONTEND_URL=https://your-domain
PUBLIC_API_URL=https://api.your-domain
PUBLIC_ORIGINS=https://your-domain
```
`NEXT_PUBLIC_API_URL=https://api.your-domain`. 

## 3. Deploy with Docker
```bash
cp .env.example .env   # fill production; DO NOT commit
docker compose -f docker-compose.yml -f docker-compose.production.yml up --build -d
```
Production overlay: no synthetic seed; not exposed DB/Redis; **migrations run**; **Caddy TLS**. 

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
Choose + verify real AI/OCR/speech/translation + (if in scope) ABDM + lab + email; BAAs; data residency; `nllb_local` model cache; `requirements-nllb`. 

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

**Bottom line:** technical real-world deployment (PostgreSQL + HTTPS + secrets + restricted registration + providers + hardening + migrations + no synthetic + admin verification + legal pages) is provided; **regulatory + clinical + legal + security + professional certification cannot be added by code alone.**
