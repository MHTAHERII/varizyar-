from functools import lru_cache
from pathlib import Path

from cryptography.fernet import Fernet
from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_ROOT_ENV = Path(__file__).resolve().parents[3] / ".env"

_DEFAULT_JWT_SECRET = "dev-only-change-me-jwt-secret-key-at-least-32-chars"
_DEFAULT_ENCRYPTION_KEY = "MDEyMzQ1Njc4OWFiY2RlZjAxMjM0NTY3ODlhYmNkZWY="
_DEFAULT_PEPPER = "dev-only-change-me-token-pepper-secret"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(_ROOT_ENV), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_debug: bool = False
    app_name: str = "VarizYar API"
    cors_origins: str = "http://localhost:3000,http://localhost:8080"

    database_url: str = "postgresql+psycopg://varizyar:varizyar_dev_pass@localhost:5432/varizyar"

    jwt_secret_key: str = _DEFAULT_JWT_SECRET
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440

    encryption_key: str = _DEFAULT_ENCRYPTION_KEY
    token_hash_pepper: str = _DEFAULT_PEPPER

    default_timezone: str = "Asia/Tehran"
    default_expiry_minutes: int = 30
    reservation_cooldown_hours: int = 24
    webhook_timeout_seconds: float = 4.0
    webhook_retry_poll_seconds: int = 15
    enable_webhook_retry_worker: bool = True
    enforce_bank_sender_whitelist: bool = False
    enable_rate_limit: bool = True
    auth_rate_limit_per_minute: int = 30
    sms_rate_limit_per_minute: int = 120

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @field_validator("encryption_key")
    @classmethod
    def validate_fernet_key(cls, value: str) -> str:
        try:
            Fernet(value.encode("utf-8"))
        except Exception as exc:
            raise ValueError(
                "ENCRYPTION_KEY must be a valid URL-safe base64 32-byte Fernet key"
            ) from exc
        return value

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        if self.is_production:
            if self.jwt_secret_key == _DEFAULT_JWT_SECRET or len(self.jwt_secret_key) < 32:
                raise ValueError("Production requires a strong custom JWT_SECRET_KEY (>=32 chars)")
            if self.encryption_key == _DEFAULT_ENCRYPTION_KEY:
                raise ValueError("Production requires a custom ENCRYPTION_KEY")
            if self.token_hash_pepper == _DEFAULT_PEPPER or len(self.token_hash_pepper) < 16:
                raise ValueError("Production requires a strong custom TOKEN_HASH_PEPPER")
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
