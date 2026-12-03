"""CLI seed entrypoint: `python -m app.services.seed_cli`."""
from __future__ import annotations

from app.core.db import SessionLocal, init_db
from app.services.seed import seed_if_empty


def main() -> None:
    init_db()
    db = SessionLocal()
    try:
        seed_if_empty(db)
    finally:
        db.close()
    print("LIFEKEY seed complete (synthetic data; no real patient info).")


if __name__ == "__main__":
    main()
