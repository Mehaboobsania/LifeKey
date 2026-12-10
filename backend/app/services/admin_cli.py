"""Secure administrator bootstrap + verification CLI. NOT an open public registration.

Examples:
    python -m app.services.admin_cli create-admin --email you@org --password '...' --name 'You'
    python -m app.services.admin_cli verify-user --email doctor@org
    python -m app.services.admin_cli list-pending
"""
from __future__ import annotations

import argparse

from app.core.db import SessionLocal, init_db
from app.core.security import hash_password
from app.models import ROLE_ADMIN, ROLE_DOCTOR, ROLE_EMERGENCY, User


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("create-admin"); c.add_argument("--email", required=True); c.add_argument("--password", required=True); c.add_argument("--name", required=True)
    v = sub.add_parser("verify-user"); v.add_argument("--email", required=True)
    sub.add_parser("list-pending")
    args = ap.parse_args()

    init_db(); db = SessionLocal()
    try:
        if args.cmd == "create-admin":
            email = args.email.strip().lower()
            if db.query(User).filter(User.email == email).first():
                print("user already exists"); return
            u = User(email=email, hashed_password=hash_password(args.password), full_name=args.name, role=ROLE_ADMIN, is_active=True)
            db.add(u); db.commit(); print("admin created", email)
        elif args.cmd == "verify-user":
            u = db.query(User).filter(User.email == args.email.strip().lower()).first()
            if not u: print("no such user"); return
            u.is_active = True
            if u.role == ROLE_DOCTOR:
                from app.models import DoctorProfile
                dp = db.query(DoctorProfile).filter(DoctorProfile.user_id == u.id).first()
                if dp: dp.verified = True
            db.commit(); print("user verified + activated", u.email, u.role)
        elif args.cmd == "list-pending":
            for u in db.query(User).filter(User.is_active == False).all():  # noqa: E712
                print(u.email, u.role, u.full_name)
    finally:
        db.close()


if __name__ == "__main__":
    main()
