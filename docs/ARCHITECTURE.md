# Architecture

> **Positioning:** LIFEKEY is a patient-owned personal medical-memory layer, **not an ABDM/ABHA portal, health-ID registry or national record exchange**. It works without ABDM/ABHA. The ABDM adapter is an optional connector seam (synthetic sandbox by default), alongside FHIR export. See the "LIFEKEY vs ABDM / ABHA" section in the README and `/why-lifekey` in the app.

```
Next.js (React/TS/Tailwind)  ──HTTPS/REST+WS──>  FastAPI
                                                   │
                         ┌─────────────────────────┼─────────────────────────┐
                         ▼                         ▼                         ▼
                    SQLAlchemy              AI provider            Speech/translation
                (Postgres/SQLite)        (local/OpenAI/...)       (simulation/azure/...)
                         │                         │
                         ▼                         ▼
                  Alembic migrations      document-processing
                                          OCR + extract + integrity
                         │
                         ▼
                  secure file storage   (+ optional Redis/Celery; optional FHIR/ABDM adapters)
```

## Layers
- **api/routers** — REST + WebSocket; auth; input validation; RBAC; resource-level checks; audit.
- **services** — domain logic: auth, documents pipeline, integrity engine, provenance, memory + knowledge graph, emergency, consent, consultation, brief, completeness, export, notifications, seed.
- **ai** — provider abstraction + local deterministic fallback + RAG + embeddings. No fabrication; no diagnosis.
- **document_processing** — validate, secure store, OCR, classify, extract, confidence.
- **speech** — language registry, translation, STT/TTS adapters, simulation.
- **integrations** — optional ABDM/ABHA connector seam (sandbox mock + unverified real adapter), FHIR export, diagnostic lab, email. None of these are required for the core patient-owned memory, upload, timeline, AI, sharing or emergency flows.

## Longitudinal memory & knowledge graph
Typed `medical_events` + typed clinical tables + `knowledge_graph_edges`. PostgreSQL relational modelling (no separate graph DB). Temporal info + source preserved. Medication continuation is NOT inferred from re-prescription.

## Integrity & provenance
Separate `integrity.py`. `conflicts` + `conflict_resolutions`; originals never overwritten. `provenance` table; labels; evidence location; verification; confidence. "Not documented" != "does not exist".

## Auth & authorisation
JWT; bcrypt; roles; `require_patient_access`; consent scope; emergency sessions. Backend-enforced.

## Honest local fallbacks
No LLM key → deterministic grounded retrieval. No OCR engine → no fabricated text + review. No speech/translation provider → labelled simulation. ABDM → sandbox mock. Lab → synthetic demo. Email → local import. All clearly labelled.
