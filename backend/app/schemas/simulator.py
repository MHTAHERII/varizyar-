from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.core.validators import validate_last4
from app.schemas.deposit import SmsIngestResponse
from app.services.bank_simulator import SIMULATED_BANKS, SimulationScenario


class SimulatedBankResponse(BaseModel):
    code: str
    name: str
    sender: str
    currency: str


class SimulatorPreviewRequest(BaseModel):
    bank_code: str = Field(default="melli", examples=["melli"])
    amount: int = Field(..., ge=1, le=10_000_000_000, description="مبلغ به تومان")
    card_id: str | None = Field(default=None)
    last4: str | None = Field(default=None)
    scenario: SimulationScenario = Field(default=SimulationScenario.DEPOSIT)
    sms_time: datetime | None = Field(default=None)
    omit_year: bool = Field(default=False)
    omit_seconds: bool = Field(default=False)
    include_last4: bool = Field(default=True)

    @field_validator("bank_code")
    @classmethod
    def check_bank_code(cls, value: str) -> str:
        code = value.strip().lower()
        if code not in SIMULATED_BANKS:
            raise ValueError(f"بانک نامعتبر است. بانک‌های مجاز: {', '.join(SIMULATED_BANKS)}")
        return code

    @field_validator("last4")
    @classmethod
    def check_last4(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return validate_last4(value)


class SimulatorPreviewResponse(BaseModel):
    bank_code: str
    bank_name: str
    sender: str
    raw_text: str


class SimulatorSendRequest(SimulatorPreviewRequest):
    custom_text: str | None = Field(default=None, max_length=2000)
    received_at: datetime | None = Field(default=None)
    device_token: str | None = Field(
        default=None,
        description=(
            "اختیاری: در صورت نبود، توکن موقت برای ارسال به /api/v1/sms/ingest ساخته و ابطال می‌شود"
        ),
    )


class SimulatorSendResponse(BaseModel):
    bank_code: str
    bank_name: str
    sender: str
    raw_text: str
    ingest_status_code: int
    ingest_result: SmsIngestResponse
