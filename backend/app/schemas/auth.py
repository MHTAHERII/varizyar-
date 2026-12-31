from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.validators import normalize_mobile


class SellerRegisterRequest(BaseModel):
    mobile: str = Field(..., examples=["09123456789"])
    password: str = Field(..., min_length=8, max_length=72)

    @field_validator("mobile")
    @classmethod
    def validate_mobile(cls, value: str) -> str:
        return normalize_mobile(value)


class SellerLoginRequest(BaseModel):
    mobile: str = Field(..., examples=["09123456789"])
    password: str = Field(..., min_length=1, max_length=72)

    @field_validator("mobile")
    @classmethod
    def validate_mobile(cls, value: str) -> str:
        return normalize_mobile(value)


class SellerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    mobile: str
    is_demo: bool
    created_at: datetime


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    seller: SellerResponse
