from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SmsIngestRequest(BaseModel):
    raw_text: str = Field(..., min_length=1, max_length=2000)
    sender: str | None = Field(default=None, max_length=64)
    received_at: datetime | None = Field(default=None)

    @field_validator("raw_text")
    @classmethod
    def check_raw_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("متن پیامک نمی‌تواند خالی باشد")
        return value


class DepositResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    card_id: str | None
    amount: int
    last4: str | None
    bank: str | None
    sms_time: datetime | None
    received_at: datetime
    tracking_no: str | None
    raw_text: str
    status: str
    payment_id: str | None


class SmsIngestResponse(BaseModel):
    deposit: DepositResponse
    duplicate: bool
    matched_payment_id: str | None
    ignore_reason: str | None
    time_precision: str | None


class DepositAssignRequest(BaseModel):
    payment_id: str = Field(..., min_length=1, max_length=36)


class DepositAssignResponse(BaseModel):
    deposit: DepositResponse
    payment_id: str
    payment_status: str
    confirmed_at: datetime | None
