import bcrypt
from fastapi import HTTPException, status

from app.core.config import settings
from app.core.security import create_access_token
from app.models.schemas import TokenResponse, UserLogin
from app.repositories.postgres_repository import PostgresRepository


class AuthService:
    def __init__(self, repository: PostgresRepository) -> None:
        self.repository = repository

    def login(self, payload: UserLogin) -> TokenResponse:
        result = self.repository.get_user_by_email(payload.email)
        if result is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
            )

        user, password_hash = result

        if not bcrypt.checkpw(payload.password.encode(), password_hash.encode()):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
            )

        token = create_access_token(user_id=user.id, role=user.role, email=user.email)
        return TokenResponse(
            access_token=token,
            token_type="bearer",
            role=user.role.value,
            expires_in=settings.jwt_access_token_ttl_minutes * 60,
        )
