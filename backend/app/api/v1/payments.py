from datetime import UTC

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_seller, get_store_by_api_key, get_webhook_http_post
from app.core.security import decrypt_secret, utc_now
from app.db.session import get_db
from app.models import (
    Card,
    Deposit,
    DepositStatus,
    Payment,
    PaymentStatus,
    Seller,
    Store,
    WebhookDelivery,
    WebhookStatus,
)
from app.schemas.payment import (
    PaymentCreateRequest,
    PaymentPublicResponse,
    SellerPaymentResponse,
    TodayStatsResponse,
)
from app.schemas.webhook import WebhookDeliveryResponse
from app.services.payment_service import (
    NoAvailableUniqueAmountError,
    OrderRefAmountConflictError,
    create_or_get_payment,
    expire_overdue_payments,
)
from app.services.sms_parser import TEHRAN_TZ
from app.services.webhook_service import HttpPostCallable, deliver_webhook_attempt

router = APIRouter(prefix="/payments", tags=["Payments"])


def _to_public_payment(payment: Payment, card: Card) -> PaymentPublicResponse:
    raw_card_number = decrypt_secret(card.card_number_encrypted)
    return PaymentPublicResponse(
        id=payment.id,
        store_id=payment.store_id,
        order_ref=payment.order_ref,
        base_amount=payment.base_amount,
        unique_amount=payment.unique_amount,
        unique_amount_rial=payment.unique_amount * 10,
        card_number=raw_card_number,
        holder_name=card.holder_name,
        bank=card.bank,
        status=payment.status,
        created_at=payment.created_at,
        expires_at=payment.expires_at,
        confirmed_at=payment.confirmed_at,
    )


@router.post("", response_model=PaymentPublicResponse, status_code=status.HTTP_201_CREATED)
def create_payment(
    payload: PaymentCreateRequest,
    response: Response,
    store: Store = Depends(get_store_by_api_key),
    db: Session = Depends(get_db),
) -> PaymentPublicResponse:
    """Create a payment with a unique Toman amount for a store order (FR-04..07, FR-32)."""
    try:
        result = create_or_get_payment(
            db,
            store=store,
            base_amount=payload.amount,
            order_ref=payload.order_ref,
        )
    except OrderRefAmountConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except NoAvailableUniqueAmountError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    card = db.get(Card, result.payment.card_id)
    if card is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="کارت مقصد متصل به پرداخت یافت نشد",
        )

    response.status_code = status.HTTP_201_CREATED if result.created else status.HTTP_200_OK
    return _to_public_payment(result.payment, card)


@router.get("", response_model=list[SellerPaymentResponse])
def list_seller_payments(
    status_filter: PaymentStatus | None = Query(default=None, alias="status"),
    store_id: str | None = Query(default=None),
    order_ref: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_seller: Seller = Depends(get_current_seller),
    db: Session = Depends(get_db),
) -> list[SellerPaymentResponse]:
    """List payments belonging to the authenticated seller's stores (FR-22)."""
    seller_store_ids = list(
        db.scalars(select(Store.id).where(Store.seller_id == current_seller.id)).all()
    )
    if not seller_store_ids:
        return []

    for sid in seller_store_ids:
        expire_overdue_payments(db, store_id=sid)
    db.commit()

    stmt = (
        select(Payment, Store.name, Card.last4)
        .join(Store, Store.id == Payment.store_id)
        .join(Card, Card.id == Payment.card_id)
        .where(Store.seller_id == current_seller.id)
    )
    if status_filter is not None:
        stmt = stmt.where(Payment.status == status_filter.value)
    if store_id is not None:
        stmt = stmt.where(Payment.store_id == store_id)
    if order_ref is not None:
        stmt = stmt.where(Payment.order_ref == order_ref.strip())

    rows = db.execute(stmt.order_by(Payment.created_at.desc()).limit(limit).offset(offset)).all()

    return [
        SellerPaymentResponse(
            id=payment.id,
            store_id=payment.store_id,
            store_name=store_name,
            card_id=payment.card_id,
            card_last4=card_last4,
            order_ref=payment.order_ref,
            base_amount=payment.base_amount,
            unique_amount=payment.unique_amount,
            status=payment.status,
            created_at=payment.created_at,
            expires_at=payment.expires_at,
            confirmed_at=payment.confirmed_at,
            deposit_id=payment.deposit_id,
        )
        for payment, store_name, card_last4 in rows
    ]


@router.get("/stats/today", response_model=TodayStatsResponse)
def get_today_stats(
    current_seller: Seller = Depends(get_current_seller),
    db: Session = Depends(get_db),
) -> TodayStatsResponse:
    """Return count and total confirmed amount for today in Asia/Tehran (FR-25)."""
    seller_store_ids = list(
        db.scalars(select(Store.id).where(Store.seller_id == current_seller.id)).all()
    )
    for sid in seller_store_ids:
        expire_overdue_payments(db, store_id=sid)
    if seller_store_ids:
        db.commit()

    now_tehran = utc_now().astimezone(TEHRAN_TZ)
    start_of_day_utc = now_tehran.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(UTC)

    if seller_store_ids:
        confirmed_count, confirmed_sum = db.execute(
            select(func.count(Payment.id), func.coalesce(func.sum(Payment.unique_amount), 0)).where(
                Payment.store_id.in_(seller_store_ids),
                Payment.status == PaymentStatus.CONFIRMED.value,
                Payment.confirmed_at >= start_of_day_utc,
            )
        ).one()
        pending_count = db.scalar(
            select(func.count(Payment.id)).where(
                Payment.store_id.in_(seller_store_ids),
                Payment.status == PaymentStatus.PENDING.value,
            )
        )
    else:
        confirmed_count, confirmed_sum, pending_count = 0, 0, 0

    unmatched_count = db.scalar(
        select(func.count(Deposit.id)).where(
            Deposit.seller_id == current_seller.id,
            Deposit.status == DepositStatus.UNMATCHED.value,
        )
    )

    return TodayStatsResponse(
        confirmed_count_today=int(confirmed_count or 0),
        confirmed_amount_today=int(confirmed_sum or 0),
        pending_count=int(pending_count or 0),
        unmatched_deposits_count=int(unmatched_count or 0),
    )


@router.get("/{payment_id}", response_model=PaymentPublicResponse)
def get_payment_status(
    payment_id: str,
    store: Store = Depends(get_store_by_api_key),
    db: Session = Depends(get_db),
) -> PaymentPublicResponse:
    """Query payment status using the store's API key (FR-21)."""
    payment = db.scalar(
        select(Payment).where(Payment.id == payment_id, Payment.store_id == store.id)
    )
    if payment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="پرداخت مورد نظر یافت نشد",
        )

    if expire_overdue_payments(db, payment_id=payment.id):
        db.commit()
        db.refresh(payment)

    card = db.get(Card, payment.card_id)
    if card is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="کارت مقصد متصل به پرداخت یافت نشد",
        )
    return _to_public_payment(payment, card)


@router.get("/{payment_id}/webhooks", response_model=list[WebhookDeliveryResponse])
def list_payment_webhooks(
    payment_id: str,
    current_seller: Seller = Depends(get_current_seller),
    db: Session = Depends(get_db),
) -> list[WebhookDeliveryResponse]:
    """List webhook delivery attempts for a payment owned by the seller."""
    payment = db.scalar(
        select(Payment)
        .join(Store, Store.id == Payment.store_id)
        .where(Payment.id == payment_id, Store.seller_id == current_seller.id)
    )
    if payment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="پرداخت مورد نظر یافت نشد",
        )

    deliveries = db.scalars(
        select(WebhookDelivery)
        .where(WebhookDelivery.payment_id == payment.id)
        .order_by(WebhookDelivery.attempt.asc(), WebhookDelivery.sent_at.asc())
    ).all()
    return [WebhookDeliveryResponse.model_validate(item) for item in deliveries]


@router.post("/{payment_id}/webhooks/retry", response_model=WebhookDeliveryResponse)
def retry_payment_webhook(
    payment_id: str,
    current_seller: Seller = Depends(get_current_seller),
    db: Session = Depends(get_db),
    http_post: HttpPostCallable = Depends(get_webhook_http_post),
) -> WebhookDeliveryResponse:
    """Manually trigger an immediate webhook delivery retry for a confirmed payment."""
    payment = db.scalar(
        select(Payment)
        .join(Store, Store.id == Payment.store_id)
        .where(Payment.id == payment_id, Store.seller_id == current_seller.id)
    )
    if payment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="پرداخت مورد نظر یافت نشد",
        )
    if payment.status != PaymentStatus.CONFIRMED.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="فقط برای پرداخت‌های تأییدشده امکان ارسال وبهوک وجود دارد",
        )

    store = db.get(Store, payment.store_id)
    if store is None or not store.webhook_url:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="آدرس وبهوک برای این فروشگاه تنظیم نشده است",
        )

    last_delivery = db.scalar(
        select(WebhookDelivery)
        .where(WebhookDelivery.payment_id == payment.id)
        .order_by(WebhookDelivery.attempt.desc())
        .limit(1)
    )
    if last_delivery is not None and last_delivery.status == WebhookStatus.DELIVERED.value:
        return WebhookDeliveryResponse.model_validate(last_delivery)

    if last_delivery is not None and last_delivery.next_retry_at is not None:
        last_delivery.next_retry_at = None
        db.commit()

    next_attempt = (last_delivery.attempt + 1) if last_delivery is not None else 1
    delivery = deliver_webhook_attempt(
        db,
        payment=payment,
        attempt=next_attempt,
        http_post=http_post,
    )
    if delivery is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="امکان ارسال وبهوک وجود ندارد",
        )
    return WebhookDeliveryResponse.model_validate(delivery)
