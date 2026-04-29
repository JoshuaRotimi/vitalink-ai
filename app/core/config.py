from pydantic import AliasChoices, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Azure Omnichannel AI Platform"
    app_env: str = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8000

    azure_openai_endpoint: str = ""
    azure_openai_api_key: str = ""
    azure_openai_chat_deployment: str = ""
    azure_openai_api_version: str = "2024-10-21"

    jwt_secret_key: str = Field(default="replace-this-secret", min_length=32)
    jwt_algorithm: str = "HS256"
    jwt_access_token_ttl_minutes: int = 60
    jwt_issuer: str = "azure-omnichannel-ai-platform"
    jwt_audience: str = "omnichannel-api"
    cors_allowed_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173"
    )

    postgres_db_url: str = Field(
        default="",
        validation_alias=AliasChoices("POSTGRES_DB_URL", "DATABASE_URL"),
    )

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @model_validator(mode="after")
    def validate_security_settings(self) -> "Settings":
        insecure_defaults = {"", "replace-this-secret", "changeme", "development-secret"}
        if self.jwt_secret_key in insecure_defaults:
            raise ValueError("JWT_SECRET_KEY must be set to a strong value in .env.")
        if self.jwt_access_token_ttl_minutes < 5:
            raise ValueError("JWT_ACCESS_TOKEN_TTL_MINUTES must be at least 5 minutes.")
        return self

    @property
    def cors_allowed_origins_list(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.cors_allowed_origins.split(",")
            if origin.strip()
        ]


settings = Settings()
