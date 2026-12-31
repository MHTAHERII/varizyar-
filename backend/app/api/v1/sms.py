from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_seller_by_device_token
from app.db.session import get_db
from app.models import Seller
from app.schemas.deposit import DepositResponse, SmsIngestRequest, SmsIngestResponse
from app.services.matching_service import ingest_sms_and_match

router = APIRouter(prefix="/sms", tags=["SMS Ingest"])


@router.post("/ingest", response_model=SmsIngestResponse)
def ingest_sms(
    payload: SmsIngestRequest,
    seller: Seller = Depends(get_seller_by_device_token),
    db: Session = Depends(get_db),
) -> SmsIngestResponse:
    """Receive bank SMS from seller's device or simulator and run matching (FR-08..17)."""
    result = ingest_sms_and_match(
        db,
        seller=seller,
        raw_text=payload.raw_text,
        sender=payload.sender,
        received_at=payload.received_at,
    )
    return SmsIngestResponse(
        deposit=DepositResponse.model_validate(result.deposit),
        duplicate=result.duplicate,
        matched_payment_id=result.matched_payment.id if result.matched_payment else None,
        ignore_reason=result.parsed.ignore_reason if result.parsed else None,
        time_precision=result.parsed.time_precision.value if result.parsed else None,
    )
