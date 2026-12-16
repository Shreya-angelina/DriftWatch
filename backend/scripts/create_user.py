"""Create a user from the command line (the password is prompted, never passed as an argument).

python -m scripts.create_user --email you@example.com --role admin
docker compose exec backend python -m scripts.create_user --email you@example.com --role editor
"""

import argparse
import getpass
import sys

from app.core.errors import AppError
from app.db import session as db_session
from app.services import auth as auth_service


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--email", required=True)
    parser.add_argument("--role", choices=["viewer", "editor", "admin"], default="viewer")
    args = parser.parse_args()
    password = getpass.getpass("Password (12+ characters): ")
    if password != getpass.getpass("Repeat password: "):
        print("Passwords do not match.", file=sys.stderr)
        return 1
    with db_session.SessionLocal() as db:
        try:
            user = auth_service.create_user(db, args.email, password, args.role)
        except AppError as exc:
            print(exc.message, file=sys.stderr)
            return 1
    print(f"Created {user.role} {user.email}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
