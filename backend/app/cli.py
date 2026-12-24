"""Command line helpers.

    python -m app.cli create-admin --phone 08012345678 --name "Your Name"

Creates (or promotes) a super administrator. The password is read from a hidden prompt.
"""
import argparse
import getpass
import sys

from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.phone import normalize_phone
from app.core.security import hash_password
from app.models.entities import User, UserRole


def create_admin(phone: str, name: str, password: str) -> None:
    if len(password) < 10:
        sys.exit("The password must be at least 10 characters.")
    normalized = normalize_phone(phone)
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.phone == normalized))
        if user is None:
            user = User(full_name=name, phone=normalized, password_hash=hash_password(password), role=UserRole.SUPER_ADMIN, is_active=True)
            db.add(user)
            action = "Created"
        else:
            user.role = UserRole.SUPER_ADMIN
            user.is_active = True
            user.password_hash = hash_password(password)
            action = "Updated"
        db.commit()
    print(f"{action} super administrator {normalized}.")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    admin = sub.add_parser("create-admin", help="create or reset a super administrator")
    admin.add_argument("--phone", required=True)
    admin.add_argument("--name", default="Platform Administrator")
    args = parser.parse_args()
    if args.command == "create-admin":
        password = getpass.getpass("Password (min 10 characters): ")
        if password != getpass.getpass("Repeat password: "):
            sys.exit("The passwords do not match.")
        create_admin(args.phone, args.name, password)


if __name__ == "__main__":
    main()
