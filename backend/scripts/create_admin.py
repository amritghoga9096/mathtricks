"""Create a platform admin user (idempotent-ish, CLI).

Usage:
    python scripts/create_admin.py --email admin@example.com --name "Admin"
    # password prompted interactively (never passed as an argument)
"""

import argparse
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.security import hash_password  # noqa: E402
from app.db.session import session_scope  # noqa: E402
from app.modules.audit.service import write_audit  # noqa: E402
from app.modules.auth import repositories as repo  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a platform admin")
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", default="Administrator")
    parser.add_argument(
        "--role",
        default="platform_super_admin",
        choices=[
            "platform_super_admin",
            "platform_admin",
            "org_owner",
            "org_admin",
            "teacher",
            "manager",
        ],
    )
    args = parser.parse_args()

    password = getpass.getpass("Password (min 8 chars): ")
    if len(password) < 8 or password.isdigit():
        print("ERROR: password too weak (min 8 chars, not all digits)")
        return 1
    confirm = getpass.getpass("Confirm password: ")
    if password != confirm:
        print("ERROR: passwords do not match")
        return 1

    with session_scope() as db:
        if repo.get_user_by_email(db, args.email) is not None:
            print(f"ERROR: user {args.email} already exists")
            return 1
        user = repo.create_user(
            db,
            email=args.email,
            password_hash=hash_password(password),
            display_name=args.name,
            email_verified=True,
        )
        repo.assign_role(db, user_id=user.id, role_key=args.role)

    write_audit(
        action="admin_user_created",
        entity_type="user",
        entity_id=str(user.id),
        after={"email": args.email, "role": args.role},
    )
    print(f"OK: {args.email} created with role {args.role}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
