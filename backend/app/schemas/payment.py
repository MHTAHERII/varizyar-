from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class PaymentCreateRequest(BaseModel):
    amount: int = Field(..., ge=1, le=10_000_000_000, description="مبلغ اصلی به تومان (عدد صحیح)")
    order_ref: str = Field(..., min_length=1, max_length=128)

    @field_validator("order_ref")
    @classmethod
    def clean_order_ref(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("شناسه سفارش نمی‌تواند خالی باشد")
        return cleaned


class PaymentPublicResponse(BaseModel):
    """Store-facing payment payload (FR-06, FR-21, NFR-02)."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    store_id: str
    order_ref: str
    base_amount: int
    unique_amount: int
    unique_amount_rial: int
    card_number: str
    holder_name: str
    bank: str
    status: str
    created_at: datetime
    expires_at: datetime
    confirmed_at: datetime | None


class SellerPaymentResponse(BaseModel):
    """Dashboard payment row for authenticated seller (FR-22)."""

    id: str
    store_id: str
    store_name: str
    card_id: str
    card_last4: str
    order_ref: str
    base_amount: int
    unique_amount: int
    status: str
    created_at: datetime
    expires_at: datetime
    confirmed_at: datetime | None
    deposit_id: str | None


class TodayStatsResponse(BaseModel):
    """Seller daily confirmation summary (FR-25, Asia/Tehran day boundary)."""

    confirmed_count_today: int
    confirmed_amount_today: int
    pending_count: int
    unmatched_deposits_count: int
