from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[4]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = Field(
        default="postgresql+asyncpg://rag:rag@127.0.0.1:5432/rag",
    )
    redis_url: str = Field(default="redis://127.0.0.1:6379/0")
    jwt_secret: str = Field(default="change-me-in-development")
    jwt_algorithm: str = Field(default="HS256")
    jwt_expire_minutes: int = Field(default=480)
    gemini_api_key: SecretStr | None = Field(default=None)
    llm_model: str = Field(default="gemini-3.8-flash")
    embedding_model: str = Field(default="gemini-embedding-001")
    embedding_dimension: int = Field(default=768, ge=1)
    vector_score_threshold: float = Field(default=0.75)
    max_upload_bytes: int = Field(default=25 * 1024 * 1024, gt=0)
    upload_dir: str = Field(default="./upload-storage")
    dev_auth_enabled: bool = Field(default=True)
    circuit_breaker_failure_threshold: int = Field(default=5)
    circuit_breaker_reset_seconds: int = Field(default=30)
    rate_limit_per_minute: int = Field(default=60)
    api_host: str = Field(default="127.0.0.1")
    api_port: int = Field(default=8000)

    @model_validator(mode="after")
    def validate_auth_secret(self) -> "Settings":
        if not self.dev_auth_enabled and (
            len(self.jwt_secret) < 32 or self.jwt_secret == "change-me-in-development"
        ):
            raise ValueError("JWT_SECRET deve ter pelo menos 32 caracteres fora do modo local.")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
