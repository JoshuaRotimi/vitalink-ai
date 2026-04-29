from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi import Depends, Header, HTTPException, status
from jose import JWTError, jwt

from app.core.config import settings
from app.models.schemas import AuthenticatedUser, Role
from app.repositories.postgres_repository import PostgresRepository


def create_access_token(user_id: str, role: Role, email: str) -> str:
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=settings.jwt_access_token_ttl_minutes)
    payload = {
        "sub": email,
        "user_id": user_id,
        "role": role.value,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": int(now.timestamp()),
        "nbf": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
        "jti": str(uuid4()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

security = HTTPBearer()

def get_current_user(creds: HTTPAuthorizationCredentials = Depends(security)) -> AuthenticatedUser:
    token = creds.credentials

    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
            options={
                "require_sub": True,
                "require_exp": True,
                "require_iat": True,
                "require_nbf": True,
                "require_jti": True,
            },
        )
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    subject = payload.get("sub")
    user_id = payload.get("user_id")
    role_value = payload.get("role")
    token_id = payload.get("jti")
    if (
        not subject
        or not user_id
        or not token_id
        or role_value not in {role.value for role in Role}
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token claims are invalid.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    repository = PostgresRepository()
    result = repository.get_user_by_email(subject)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User for token no longer exists.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user, _password_hash = result
    if user.id != user_id or user.role.value != role_value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Token no longer matches current user permissions.",
        )

    return AuthenticatedUser(
        id=user.id,
        email=user.email,
        role=user.role,
        token_id=token_id,
    )


def require_role(*allowed_roles: Role) -> Callable[[AuthenticatedUser], AuthenticatedUser]:
    def validator(
        current_user: AuthenticatedUser = Depends(get_current_user),
    ) -> AuthenticatedUser:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions.",
            )
        return current_user

    return validator
