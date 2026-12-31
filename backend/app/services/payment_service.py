import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import ensure_utc, utc_now
from app.models import AmountReservation, Payment, PaymentStatus, Store

MIN_UNIQUE_OFFSET = 1
MAX_UNIQUE_OFFSET = 999
MAX_ALLOCATION_RETRIES = 25


class PaymentServiceError(Exception):
    """Base domain error for payment operations."""


class OrderRefAmountConflictError(PaymentServiceError):
    """Raised when an active payment exists for (store_id, order_ref) with a different amount."""


class NoAvailableUniqueAmountError(PaymentServiceError):
    """Raised when all 1..999 unique amounts for a card+base_amount are currently reserved."""


@dataclass(frozen=True)
class PaymentCreationResult:
    payment: Payment
    created: bool


def expire_overdue_payments(
    db: Session,
    *,
    now: datetime | None = None,
    card_id: str | None = None,
    store_id: str | None = None,
    order_ref: str | None = None,
    payment_id: str | None = None,
) -> int:
    """Lazily transition overdue pending payments to expired status (FR-07, stateless NFR-05)."""
    current_time = ensure_utc(now) if now else utc_now()
    stmt = (
        update(Payment)
        .where(
            Payment.status == PaymentStatus.PENDING.value,
            Payment.expires_at <= current_time,
        )
        .values(status=PaymentStatus.EXPIRED.value)
    )
    if card_id is not None:
        stmt = stmt.where(Payment.card_id == card_id)
    if store_id is not None:
        stmt = stmt.where(Payment.store_id == store_id)
    if order_ref is not None:
        stmt = stmt.where(Payment.order_ref == order_ref)
    if payment_id is not None:
        stmt = stmt.where(Payment.id == payment_id)

    result = db.execute(stmt, execution_options={"synchronize_session": False})
    return int(result.rowcount or 0)


def release_expired_reservations(
    db: Session,
    *,
    card_id: str,
    now: datetime | None = None,
) -> int:
    """Delete AmountReservation records whose 24h post-expiry cooldown has passed (FR-07)."""
    current_time = ensure_utc(now) if now else utc_now()
    result = db.execute(
        delete(AmountReservation).where(
            AmountReservation.card_id == card_id,
            AmountReservation.release_at <= current_time,
        ),
        execution_options={"synchronize_session": False},
    )
    return int(result.rowcount or 0)


def _find_active_payment_by_order_ref(
    db: Session,
    *,
    store_id: str,
    order_ref: str,
) -> Payment | None:
    return db.scalar(
        select(Payment).where(
            Payment.store_id == store_id,
            Payment.order_ref == order_ref,
            Payment.status.in_([PaymentStatus.PENDING.value, PaymentStatus.CONFIRMED.value]),
        )
    )


def _get_available_offsets(
    db: Session,
    *,
    card_id: str,
    base_amount: int,
    now: datetime,
) -> list[int]:
    min_amount = base_amount + MIN_UNIQUE_OFFSET
    max_amount = base_amount + MAX_UNIQUE_OFFSET

    taken_amounts = set(
        db.scalars(
            select(AmountReservation.unique_amount).where(
                AmountReservation.card_id == card_id,
                AmountReservation.unique_amount >= min_amount,
                AmountReservation.unique_amount <= max_amount,
                AmountReservation.release_at > now,
            )
        ).all()
    )
    return [
        offset
        for offset in range(MIN_UNIQUE_OFFSET, MAX_UNIQUE_OFFSET + 1)
        if (base_amount + offset) not in taken_amounts
    ]


def create_or_get_payment(
    db: Session,
    *,
    store: Store,
    base_amount: int,
    order_ref: str,
    now: datetime | None = None,
) -> PaymentCreationResult:
    """Create a payment with a DB-guaranteed unique amount per card (FR-04..07, FR-32).

    Idempotency (FR-32):
    - If a pending/confirmed payment exists for (store_id, order_ref) with the same base_amount,
      return it (created=False).
    - If it exists with a different base_amount, raise OrderRefAmountConflictError (HTTP 409).
    - If only expired payment(s) exist, create a brand-new payment with a fresh unique amount.
    """
    current_time = ensure_utc(now) if now else utc_now()
    settings = get_settings()

    # Step 1: Lazily expire overdue payments for this order_ref so expired orders can be retried
    expired_count = expire_overdue_payments(
        db,
        now=current_time,
        store_id=store.id,
        order_ref=order_ref,
    )
    if expired_count:
        db.commit()

    # Step 2: Check FR-32 active payment for (store_id, order_ref)
    existing = _find_active_payment_by_order_ref(db, store_id=store.id, order_ref=order_ref)
    if existing is not None:
        if existing.base_amount != base_amount:
            raise OrderRefAmountConflictError(
                "برای این شناسه سفارش یک پرداخت فعال با مبلغ متفاوت وجود دارد"
            )
        return PaymentCreationResult(payment=existing, created=False)

    # Step 3: Free reservations whose release_at (expires_at + 24h) has passed
    release_expired_reservations(db, card_id=store.card_id, now=current_time)
    db.commit()

    expires_at = current_time + timedelta(minutes=store.expiry_minutes)
    release_at = expires_at + timedelta(hours=settings.reservation_cooldown_hours)

    rng = secrets.SystemRandom()

    for _attempt in range(MAX_ALLOCATION_RETRIES):
        available_offsets = _get_available_offsets(
            db,
            card_id=store.card_id,
            base_amount=base_amount,
            now=current_time,
        )
        if not available_offsets:
            raise NoAvailableUniqueAmountError(
                "در حال حاضر مبلغ یکتای آزاد برای این کارت باقی نمانده است"
            )

        chosen_offset = rng.choice(available_offsets)
        unique_amount = base_amount + chosen_offset

        payment = Payment(
            store_id=store.id,
            card_id=store.card_id,
            order_ref=order_ref,
            base_amount=base_amount,
            unique_amount=unique_amount,
            status=PaymentStatus.PENDING.value,
            created_at=current_time,
            expires_at=expires_at,
        )

        try:
            db.add(payment)
            db.flush()
            reservation = AmountReservation(
                card_id=store.card_id,
                unique_amount=unique_amount,
                payment_id=payment.id,
                release_at=release_at,
            )
            db.add(reservation)
            db.commit()
            db.refresh(payment)
            return PaymentCreationResult(payment=payment, created=True)
        except IntegrityError:
            db.rollback()
            # Check if a concurrent request created an active payment for the same order_ref
            winner = _find_active_payment_by_order_ref(db, store_id=store.id, order_ref=order_ref)
            if winner is not None:
                if winner.base_amount != base_amount:
                    raise OrderRefAmountConflictError(
                        "برای این شناسه سفارش یک پرداخت فعال با مبلغ متفاوت وجود دارد"
                    ) from None
                return PaymentCreationResult(payment=winner, created=False)
            # Otherwise another concurrent payment took the same (card_id, unique_amount); retry!
            continue

    raise NoAvailableUniqueAmountError(
        "به دلیل ترافیک همزمان بالا، تخصیص مبلغ یکتا ناموفق بود؛ لطفاً دوباره تلاش کنید"
    )
