# Security & privacy notes

## What is production-ready (in this build)
- bcrypt password hashing (cost 12); no plaintext storage.
- JWT access tokens; short TTL; `SECRET_KEY` from env; no hardcoded secrets.
- RBAC + resource-level authorisation enforced in backend on every protected endpoint; hiding UI is not relied upon.
- Administrators do NOT automatically have medical access (separate system ops).
- Consent + permission checks for doctor/family/caregiver/emergency; scope + record-specific; expiry; revocation.
- Secure QR: random 256-bit token; contains identifier URL only; no PHI; revocation; regeneration invalidates old; expiry; safe invalid/expired handling.
- Emergency access: authenticated professional + role; required reason; time-limited session; revocation; rate limiting; patient notification; full audit; connectivity fallback; nothing implies QR==doctor.
- Rate limiting (auth + emergency + global); in-memory.
- Input validation (Pydantic); file type + size + magic-byte content validation; random storage names; access-controlled downloads; original preserved.
- Secure file storage; `STORAGE_DIR` outside web root; no PHI in filenames.
- **JWT access + refresh tokens**; refresh **rotation** + **revocation** + `/auth/logout`; refresh tokens **hashed** at rest; short access TTL.
- **Redis-backed rate limiting** (optional; graceful in-memory fallback); auth + emergency + global.
- **At-rest encryption** for local file storage when `STORAGE_ENCRYPTION_KEY` (Fernet) is set; transparent decrypt on read; invalid key => honest error (never silent plaintext).
- Append-only audit events; safe error messages (no internals); security headers; CORS; no hardcoded secrets; `.env`.
- Data retention + deletion (per-record delete + deletion request); patient data export.
- Honest non-fabrication; unclear medical info flagged `requires_review`; conflicts not silently resolved.

## Needs further production hardening (documented, not claimed)
- TLS/HTTPS at deployment (encryption in transit not forced in local dev).
- CSRF hardening (API uses Bearer header, not cookies; still validate origins); access-token blocklist beyond short TTL (refresh revocation is implemented).
- S3/object-storage adapter (local encrypted storage is implemented; S3 is a seam); key management/rotation for `STORAGE_ENCRYPTION_KEY`.
- Multi-instance session store for rate limiting + revocation across instances (Redis rate limit + refresh revocation are implemented; verify your deployment).
- Automated secret scanning; no automated PHI scrubbing of logs.
- Formal penetration test; CSRF hardening (token in header used); refresh-token rotation.
- Regulatory compliance (HIPAA/GDPR/ABDM) — **not claimed**.
- Real ABDM/lab integrations require provider credentials + audit review. ABDM stays a synthetic sandbox mock.
- OCR / speech / translation have **real offline engines** (`scripts/setup-local-ai.ps1`) and optional cloud adapters; no medical output is verified automatically.
- Outbound email is real only with `EMAIL_DELIVERY=smtp`; the default outbox writes files locally and is not delivery.
- Local model files and uploads must be protected like PHI on the host; model caches are not encrypted by default.

## Local academic demonstration
Synthetic data only. Default SQLite. No real patient data.

