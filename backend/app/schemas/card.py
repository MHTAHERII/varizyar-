from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.validators import validate_iranian_card, validate_last4


class CardCreateRequest(BaseModel):
    card_number: str = Field(..., examples=["6037991122334455"])
    holder_name: str = Field(..., min_length=2, max_length=120)
    bank: str | None = Field(default=None, max_length=64)
    account_last4: str | None = Field(default=None, examples=["4321"])

    @field_validator("card_number")
    @classmethod
    def check_card_number(cls, value: str) -> str:
        return validate_iranian_card(value)

    @field_validator("holder_name")
    @classmethod
    def check_holder_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("نام صاحب کارت باید حداقل ۲ کاراکتر باشد")
        return cleaned

    @field_validator("bank")
    @classmethod
    def check_bank(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("account_last4")
    @classmethod
    def check_account_last4(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return validate_last4(value)


class CardUpdateRequest(BaseModel):
    holder_name: str | None = Field(default=None, min_length=2, max_length=120)
    bank: str | None = Field(default=None, min_length=2, max_length=64)
    account_last4: str | None = Field(default=None)

    @field_validator("holder_name")
    @classmethod
    def check_holder_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("نام صاحب کارت باید حداقل ۲ کاراکتر باشد")
        return cleaned

    @field_validator("bank")
    @classmethod
    def check_bank(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("نام بانک معتبر نیست")
        return cleaned

    @field_validator("account_last4")
    @classmethod
    def check_account_last4(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not value.strip():
            return None
        return validate_last4(value)


class CardSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    holder_name: str
    bank: str
    last4: str
    account_last4: str | None
    masked_card_number: str
    created_at: datetime


class CardDetailResponse(CardSummaryResponse):
    """Full card number is returned ONLY to the owning seller (NFR-02)."""

    card_number: str
