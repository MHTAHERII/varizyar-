from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy.orm import Session, sessionmaker

from app.api.deps import get_seller_by_device_token, get_webhook_http_post
from app.db.session import get_db
from app.models import Seller
from app.schemas.deposit import DepositResponse, SmsIngestRequest, SmsIngestResponse
from app.services.matching_service import ingest_sms_and_match
from app.services.webhook_service import (
    HttpPostCallable,
    dispatch_initial_webhook_in_background,
)

router = APIRouter(prefix="/sms", tags=["SMS Ingest"])


@router.post("/ingest", response_model=SmsIngestResponse)
def ingest_sms(
    payload: SmsIngestRequest,
    background_tasks: BackgroundTasks,
    seller: Seller = Depends(get_seller_by_device_token),
    db: Session = Depends(get_db),
    http_post: HttpPostCallable = Depends(get_webhook_http_post),
) -> SmsIngestResponse:
    """Receive bank SMS from seller's device or simulator and run matching (FR-08..17, FR-19)."""
    result = ingest_sms_and_match(
        db,
        seller=seller,
        raw_text=payload.raw_text,
        sender=payload.sender,
        received_at=payload.received_at,
    )

    if not result.duplicate and result.matched_payment is not None:
        bind = db.get_bind()
        session_factory = sessionmaker(
            bind=bind, autocommit=False, autoflush=False, expire_on_commit=False
        )
        background_tasks.add_task(
            dispatch_initial_webhook_in_background,
            result.matched_payment.id,
            session_factory=session_factory,
            http_post=http_post,
        )

    return SmsIngestResponse(
        deposit=DepositResponse.model_validate(result.deposit),
        duplicate=result.duplicate,
        matched_payment_id=result.matched_payment.id if result.matched_payment else None,
        ignore_reason=result.parsed.ignore_reason if result.parsed else None,
        time_precision=result.parsed.time_precision.value if result.parsed else None,
    )
