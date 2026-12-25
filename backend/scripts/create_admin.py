"""Secure server-side CLI script to create or promote an admin user."""
from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.database import SessionLocal, init_db
from app.services.auth_service import ensure_admin_user


def main() -> None:
    parser = argparse.ArgumentParser(description="Create or promote an admin user in Krikbuzz Live.")
    parser.add_argument("--email", required=True, help="Admin email address")
    parser.add_argument("--name", default="Krikbuzz Admin", help="Admin display name")
    parser.add_argument("--password", help="Admin password (prompted securely if omitted)")
    args = parser.parse_args()

    password = args.password or getpass.getpass("Enter admin password (min 6 chars): ")
    if len(password) < 6:
        print("Error: Password must be at least 6 characters.", file=sys.stderr)
        sys.exit(1)

    init_db()
    with SessionLocal() as db:
        user = ensure_admin_user(db, email=args.email, password=password, name=args.name)
        print(f"Admin ready: id={user.id} email={user.email} name={user.name} role={user.role}")


if __name__ == "__main__":
    main()
