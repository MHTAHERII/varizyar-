import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_demo_seller
from app.core.security import generate_device_token, utc_now
from app.db.session import get_db
from app.models import Card, DeviceToken, Seller
from app.schemas.deposit import SmsIngestResponse
from app.schemas.simulator import (
    SimulatedBankResponse,
    SimulatorPreviewRequest,
    SimulatorPreviewResponse,
    SimulatorSendRequest,
    SimulatorSendResponse,
)
from app.services.bank_simulator import SIMULATED_BANKS, generate_bank_sms

router = APIRouter(prefix="/simulator", tags=["Bank Simulator (Demo Only)"])


def _resolve_card_suffixes(
    db: Session,
    *,
    seller: Seller,
    card_id: str | None,
    explicit_last4: str | None,
) -> tuple[str | None, str | None]:
    if explicit_last4:
        return explicit_last4, explicit_last4

    if card_id:
        card = db.scalar(select(Card).where(Card.id == card_id, Card.seller_id == seller.id))
        if card is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="کارت انتخاب‌شده برای شبیه‌ساز یافت نشد",
            )
        return card.last4, card.account_last4 or card.last4

    first_card = db.scalar(
        select(Card).where(Card.seller_id == seller.id).order_by(Card.created_at.asc()).limit(1)
    )
    if first_card is not None:
        return first_card.last4, first_card.account_last4 or first_card.last4

    return "4455", "4455"


@router.get("/banks", response_model=list[SimulatedBankResponse])
def list_simulated_banks(
    _demo_seller: Seller = Depends(get_demo_seller),
) -> list[SimulatedBankResponse]:
    """List Iranian banks supported by the demo simulator (FR-31)."""
    return [
        SimulatedBankResponse(
            code=info.code,
            name=info.name,
            sender=info.sender,
            currency=info.currency,
        )
        for info in SIMULATED_BANKS.values()
    ]


@router.post("/preview", response_model=SimulatorPreviewResponse)
def preview_simulated_sms(
    payload: SimulatorPreviewRequest,
    demo_seller: Seller = Depends(get_demo_seller),
    db: Session = Depends(get_db),
) -> SimulatorPreviewResponse:
    """Preview a realistic bank SMS without ingesting it (FR-31)."""
    last4, acct_last4 = _resolve_card_suffixes(
        db,
        seller=demo_seller,
        card_id=payload.card_id,
        explicit_last4=payload.last4,
    )
    generated = generate_bank_sms(
        bank_code=payload.bank_code,
        amount_toman=payload.amount,
        last4=last4,
        account_last4=acct_last4,
        scenario=payload.scenario,
        sms_time=payload.sms_time,
        omit_year=payload.omit_year,
        omit_seconds=payload.omit_seconds,
        include_last4=payload.include_last4,
    )
    return SimulatorPreviewResponse(
        bank_code=generated.bank_code,
        bank_name=generated.bank_name,
        sender=generated.sender,
        raw_text=generated.raw_text,
    )


@router.post("/send", response_model=SimulatorSendResponse)
async def send_simulated_sms(
    payload: SimulatorSendRequest,
    request: Request,
    demo_seller: Seller = Depends(get_demo_seller),
    db: Session = Depends(get_db),
) -> SimulatorSendResponse:
    """Generate realistic bank SMS and send it to the REAL /api/v1/sms/ingest endpoint (FR-31)."""
    last4, acct_last4 = _resolve_card_suffixes(
        db,
        seller=demo_seller,
        card_id=payload.card_id,
        explicit_last4=payload.last4,
    )
    generated = generate_bank_sms(
        bank_code=payload.bank_code,
        amount_toman=payload.amount,
        last4=last4,
        account_last4=acct_last4,
        scenario=payload.scenario,
        sms_time=payload.sms_time,
        omit_year=payload.omit_year,
        omit_seconds=payload.omit_seconds,
        include_last4=payload.include_last4,
    )
    sms_text = payload.custom_text.strip() if payload.custom_text else generated.raw_text

    ephemeral_token_record: DeviceToken | None = None
    raw_device_token = payload.device_token
    if not raw_device_token:
        raw_device_token, token_hash, token_prefix = generate_device_token()
        ephemeral_token_record = DeviceToken(
            seller_id=demo_seller.id,
            name="شبیه‌ساز دمو (موقت)",
            token_hash=token_hash,
            token_prefix=token_prefix,
        )
        db.add(ephemeral_token_record)
        db.commit()

    ingest_body: dict[str, str] = {
        "raw_text": sms_text,
        "sender": generated.sender,
    }
    if payload.received_at is not None:
        ingest_body["received_at"] = payload.received_at.isoformat()

    try:
        transport = httpx.ASGITransport(app=request.app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://varizyar.internal",
        ) as asgi_client:
            ingest_resp = await asgi_client.post(
                "/api/v1/sms/ingest",
                headers={"X-Device-Token": raw_device_token},
                json=ingest_body,
            )
    finally:
        if ephemeral_token_record is not None:
            token_to_revoke = db.get(DeviceToken, ephemeral_token_record.id)
            if token_to_revoke is not None and token_to_revoke.revoked_at is None:
                token_to_revoke.revoked_at = utc_now()
                db.commit()

    if ingest_resp.status_code != status.HTTP_200_OK:
        detail = ingest_resp.json().get("detail", "خطا در ارسال پیامک به sms/ingest")
        raise HTTPException(status_code=ingest_resp.status_code, detail=detail)

    return SimulatorSendResponse(
        bank_code=generated.bank_code,
        bank_name=generated.bank_name,
        sender=generated.sender,
        raw_text=sms_text,
        ingest_status_code=ingest_resp.status_code,
        ingest_result=SmsIngestResponse.model_validate(ingest_resp.json()),
    )
