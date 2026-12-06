import argparse
from getpass import getpass

from sqlmodel import Session

from mock_api.auth import hash_password
from mock_api.database import engine, init_db
from mock_api.models import AuthAccountTable, Role, UserTable
from mock_api.seed import seed_initial_data


def main():
    parser = argparse.ArgumentParser(description="Create a SmartOps login account locally.")
    parser.add_argument("user_id", help="Existing profile ID or a new ID with --name and --email")
    parser.add_argument("--role", choices=[role.value for role in Role], default=Role.USER.value)
    parser.add_argument("--name", help="Name for a new profile")
    parser.add_argument("--email", help="Email for a new profile")
    args = parser.parse_args()

    user_id = args.user_id.strip().upper()
    if not user_id or len(user_id) > 64:
        parser.error("User ID must contain 1 to 64 characters.")

    password = getpass("New password: ")
    if not 12 <= len(password) <= 1024 or password != getpass("Confirm password: "):
        parser.error("The passwords must match and contain 12 to 1024 characters.")

    init_db()
    with Session(engine) as db:
        seed_initial_data(db)
        if db.get(AuthAccountTable, user_id):
            parser.error(f"A login account already exists for {user_id}.")
        if db.get(UserTable, user_id) is None:
            if not args.name or not args.email:
                parser.error("A new profile requires both --name and --email.")
            db.add(UserTable(user_id=user_id, name=args.name, email=args.email))
            db.flush()
        db.add(AuthAccountTable(
            user_id=user_id, role=Role(args.role), password_hash=hash_password(password),
        ))
        db.commit()

    print(f"Created {args.role} login for {user_id}.")


if __name__ == "__main__":
    main()
