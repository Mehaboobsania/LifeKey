# database

- `schema.sql` — DDL reference dump. **Authoritative schema = Alembic migrations in `../migrations`.**
- Run `alembic -c migrations/alembic.ini upgrade head`.
- `DATABASE_URL`: SQLite (default local `sqlite:///./storage/lifekey.db`) or PostgreSQL (`postgresql+psycopg://...`). pgvector optional where available; not required.
- Complete relational model (see `backend/app/models/__init__.py`): users, roles, patient/doctor profiles, family/caregiver, medical identity, QR, consent, permissions, access tokens, emergency sessions, documents, extracted facts, medical events, conditions, allergies, medications, prescriptions, lab tests/results, consultations, transcripts, translations, summaries, episodes, knowledge-graph edges, provenance, conflicts + resolutions, notifications, audit events, AI conversations/messages, context briefs, integration configs, ABDM consents, appointments. Foreign keys, indexes, constraints, timestamps. Medical facts are typed rows, not one JSON blob.
