from datetime import datetime

from pydantic import BaseModel, ConfigDict


class WebhookDeliveryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    payment_id: str
    attempt: int
    status: str
    response_code: int | None
    error_message: str | None
    next_retry_at: datetime | None
    sent_at: datetime
