import argparse
import getpass
from uuid import uuid4

from app.models.schemas import Role, UserCreate
from app.repositories.postgres_repository import PostgresRepository


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Create the initial admin user.")
    parser.add_argument("--email", required=True, help="Admin email address.")
    parser.add_argument("--full-name", required=True, help="Admin full name.")
    parser.add_argument(
        "--password",
        help="Admin password. Omit to be prompted securely.",
    )
    return parser.parse_args()


def prompt_for_password() -> str:
    first = getpass.getpass("Admin password: ")
    second = getpass.getpass("Confirm password: ")
    if first != second:
        raise SystemExit("Passwords did not match.")
    if len(first) < 12:
        raise SystemExit("Password must be at least 12 characters long.")
    return first


def main() -> None:
    args = parse_args()
    password = args.password or prompt_for_password()
    if len(password) < 12:
        raise SystemExit("Password must be at least 12 characters long.")

    repository = PostgresRepository()
    repository.bootstrap()

    if repository.get_user_by_email(args.email) is not None:
        raise SystemExit("A user with that email already exists.")

    user = repository.create_user(
        str(uuid4()),
        UserCreate(
            email=args.email,
            full_name=args.full_name,
            role=Role.admin,
            password=password,
        ),
    )
    print(f"Created admin user {user.email} with id {user.id}")


if __name__ == "__main__":
    main()
