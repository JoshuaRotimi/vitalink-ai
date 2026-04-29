"""
Seed script: creates an admin user in the configured Postgres database.
Run with: python -m scripts.seed_admin
"""
import sys
import os

# Ensure project root is on the path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from uuid import uuid4
from app.repositories.postgres_repository import PostgresRepository
from app.models.schemas import UserCreate, Role

def main() -> None:
    repo = PostgresRepository()
    repo.bootstrap()

    email = "admin@demo.com"
    password = "Admin1234567!"

    existing = repo.get_user_by_email(email)
    if existing:
        print(f"Admin user already exists: {email}")
        return

    user = repo.create_user(
        str(uuid4()),
        UserCreate(
            email=email,
            full_name="Demo Admin",
            role=Role.admin,
            password=password,
        ),
    )
    print(f"Created admin user:")
    print(f"  Email   : {user.email}")
    print(f"  Password: {password}")
    print(f"  Role    : {user.role}")
    print(f"  ID      : {user.id}")
    print()
    print("Login with: POST /auth/login")
    print('  {"email": "admin@demo.com", "password": "Admin1234567!"}')


if __name__ == "__main__":
    main()
