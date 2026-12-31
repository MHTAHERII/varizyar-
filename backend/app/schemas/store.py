from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.config import get_settings
from app.core.validators import validate_webhook_url


class StoreCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    card_id: str = Field(..., min_length=1, max_length=36)
    webhook_url: str | None = Field(default=None, max_length=500)
    expiry_minutes: int = Field(default=30, ge=5, le=1440)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("نام فروشگاه باید حداقل ۲ کاراکتر باشد")
        return cleaned

    @field_validator("webhook_url")
    @classmethod
    def check_webhook_url(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return validate_webhook_url(value, require_https=get_settings().is_production)


class StoreUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    card_id: str | None = Field(default=None, min_length=1, max_length=36)
    webhook_url: str | None = Field(default=None, max_length=500)
    expiry_minutes: int | None = Field(default=None, ge=5, le=1440)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("نام فروشگاه باید حداقل ۲ کاراکتر باشد")
        return cleaned

    @field_validator("webhook_url")
    @classmethod
    def check_webhook_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not value.strip():
            return ""
        return validate_webhook_url(value, require_https=get_settings().is_production)


class StoreResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    card_id: str
    name: str
    api_key_prefix: str
    webhook_url: str | None
    webhook_secret_masked: str
    expiry_minutes: int
    created_at: datetime


class StoreCreatedResponse(StoreResponse):
    """Returned ONLY on store creation (FR-03): api_key is never shown again."""

    api_key: str
    webhook_secret: str


class ApiKeyRegeneratedResponse(BaseModel):
    store_id: str
    api_key: str
    api_key_prefix: str


class WebhookSecretRegeneratedResponse(BaseModel):
    store_id: str
    webhook_secret: str
    webhook_secret_masked: str
