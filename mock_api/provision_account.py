import argparse
from getpass import getpass

from sqlalchemy import delete, text
from sqlmodel import Session

from mock_api.auth import account_ids_for_email, hash_password
from mock_api.database import engine, init_db
from mock_api.models import AuthAccountTable, AuthSessionTable, Role, UserTable
from mock_api.seed import seed_initial_data


def _prompt_password_hash(parser: argparse.ArgumentParser) -> str:
    password = getpass("New password: ")
    if not 12 <= len(password) <= 1024 or password != getpass("Confirm password: "):
        parser.error("The passwords must match and contain 12 to 1024 characters.")
    return hash_password(password)


def _manage_account(parser: argparse.ArgumentParser, user_id: str, operation: str) -> None:
    password_hash = _prompt_password_hash(parser) if operation == "reset-password" else None
    init_db()
    with Session(engine) as db:
        db.exec(text("BEGIN IMMEDIATE"))
        account = db.get(AuthAccountTable, user_id)
        if account is None:
            parser.error(f"No login account exists for {user_id}.")

        if password_hash is not None:
            account.password_hash = password_hash
        else:
            account.is_active = operation == "enable"

        if operation != "enable":
            db.exec(delete(AuthSessionTable).where(AuthSessionTable.user_id == user_id))
        db.commit()

    messages = {
        "reset-password": "Reset password and revoked sessions for",
        "disable": "Disabled login and revoked sessions for",
        "enable": "Enabled login for",
    }
    print(f"{messages[operation]} {user_id}.")


def main():
    parser = argparse.ArgumentParser(description="Create and manage SmartOps login accounts locally.")
    parser.add_argument("user_id", help="Existing profile ID or a new ID with --name and --email")
    parser.add_argument("--role", choices=[role.value for role in Role], help="Role for a new login (default: user)")
    parser.add_argument("--name", help="Name for a new profile")
    parser.add_argument("--email", help="Email for a new profile")
    operations = parser.add_mutually_exclusive_group()
    operations.add_argument(
        "--reset-password", dest="operation", action="store_const", const="reset-password",
        help="Set a new password and revoke all sessions",
    )
    operations.add_argument(
        "--disable", dest="operation", action="store_const", const="disable",
        help="Disable login and revoke all sessions",
    )
    operations.add_argument(
        "--enable", dest="operation", action="store_const", const="enable",
        help="Enable login for an existing account",
    )
    args = parser.parse_args()

    user_id = args.user_id.strip().upper()
    if not user_id or len(user_id) > 64:
        parser.error("User ID must contain 1 to 64 characters.")

    if args.operation:
        if any(value is not None for value in (args.role, args.name, args.email)):
            parser.error("--role, --name, and --email apply only when creating a login.")
        _manage_account(parser, user_id, args.operation)
        return

    role = Role(args.role) if args.role else Role.USER
    password_hash = _prompt_password_hash(parser)
    init_db()
    with Session(engine) as db:
        seed_initial_data(db)
        db.rollback()
        db.exec(text("BEGIN IMMEDIATE"))
        if db.get(AuthAccountTable, user_id):
            parser.error(f"A login account already exists for {user_id}.")
        profile = db.get(UserTable, user_id)
        if profile is None:
            if not args.name or not args.email or not args.email.strip():
                parser.error("A new profile requires both --name and --email.")
            profile = UserTable(user_id=user_id, name=args.name, email=args.email.strip().lower())
            db.add(profile)
            db.flush()
        if account_ids_for_email(db, profile.email):
            parser.error("A login account already uses this email.")
        db.add(AuthAccountTable(
            user_id=user_id, role=role, password_hash=password_hash,
        ))
        db.commit()

    print(f"Created {role.value} login for {user_id}.")


if __name__ == "__main__":
    main()
