from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DeviceTokenCreateRequest(BaseModel):
    name: str = Field(default="گوشی فروشنده", min_length=2, max_length=100)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("نام دستگاه باید حداقل ۲ کاراکتر باشد")
        return cleaned


class DeviceTokenResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    token_prefix: str
    is_active: bool
    revoked_at: datetime | None
    created_at: datetime


class DeviceTokenCreatedResponse(DeviceTokenResponse):
    """Raw device token is returned ONLY ONCE at creation time (FR-08)."""

    token: str
