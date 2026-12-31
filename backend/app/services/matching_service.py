from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import ensure_utc, utc_now
from app.models import (
    AmountReservation,
    Card,
    Deposit,
    DepositStatus,
    Payment,
    PaymentStatus,
    Seller,
    Store,
)
from app.services.payment_service import expire_overdue_payments
from app.services.sms_parser import (
    ParsedSMS,
    TimePrecision,
    compute_sms_dedup_hash,
    is_sender_allowed,
    normalize_persian_text,
    parse_bank_sms,
)

UNTIMED_SMS_DEDUP_WINDOW_MINUTES = 5

PaymentConfirmedHook = Callable[[Session, Payment], None]


class MatchingError(Exception):
    """Base error for manual review and matching operations."""


class DepositNotFoundError(MatchingError):
    """Deposit does not exist or does not belong to seller."""


class DepositStateError(MatchingError):
    """Deposit is not in unmatched state."""


class PaymentNotFoundError(MatchingError):
    """Payment does not exist or does not belong to seller."""


class PaymentStateError(MatchingError):
    """Payment is already confirmed or already linked to a deposit."""


@dataclass(frozen=True)
class SmsIngestResult:
    deposit: Deposit
    duplicate: bool
    matched_payment: Payment | None = None
    parsed: ParsedSMS | None = None
    candidate_count: int = 0


def _is_within_payment_window(
    *,
    deposit_time: datetime,
    received_at: datetime,
    payment: Payment,
    time_precision: TimePrecision,
    late_sms_max_hours: int,
) -> bool:
    """Evaluate FR-14 & FR-33 time criteria."""
    dep_utc = ensure_utc(deposit_time)
    recv_utc = ensure_utc(received_at)
    created_utc = ensure_utc(payment.created_at)
    expires_utc = ensure_utc(payment.expires_at)

    # FR-14: SMS must arrive at most 24 hours after payment expiry
    if recv_utc > expires_utc + timedelta(hours=late_sms_max_hours):
        return False

    # FR-33: Compare at minute precision when SMS omits seconds,
    # and at second precision when SMS has HH:MM:SS (bank SMS never carry microseconds).
    if time_precision == TimePrecision.MINUTE:
        dep_min = dep_utc.replace(second=0, microsecond=0)
        created_min = created_utc.replace(second=0, microsecond=0)
        expires_min = expires_utc.replace(second=0, microsecond=0)
        return created_min <= dep_min <= expires_min

    if time_precision == TimePrecision.SECOND:
        dep_sec = dep_utc.replace(microsecond=0)
        created_sec = created_utc.replace(microsecond=0)
        expires_sec = expires_utc.replace(microsecond=0)
        return created_sec <= dep_sec <= expires_sec

    return created_utc <= dep_utc <= expires_utc


def _bank_family(bank: str | None) -> str | None:
    if not bank:
        return None
    cleaned = bank.strip()
    if cleaned in ("بلوبانک (سامان)", "بلوبانک", "بلو", "سامان"):
        return "سامان"
    return cleaned


def _resolve_candidate_cards(
    seller_cards: list[Card],
    last4: str | None,
    bank: str | None = None,
) -> list[Card]:
    """Identify eligible cards for matching per FR-14.

    - If SMS contains last4, match against card.last4 OR card.account_last4.
    - If SMS lacks last4 (e.g., real BluBank SMS):
      * Allow auto-match when seller has exactly 1 card, OR
      * When SMS identifies a bank and seller has exactly 1 card of that bank family.
    """
    if last4:
        return [
            card
            for card in seller_cards
            if card.last4 == last4 or (card.account_last4 and card.account_last4 == last4)
        ]
    if len(seller_cards) == 1:
        return seller_cards
    sms_family = _bank_family(bank)
    if sms_family:
        bank_matches = [card for card in seller_cards if _bank_family(card.bank) == sms_family]
        if len(bank_matches) == 1:
            return bank_matches
    return []


def _ensure_post_confirmation_reservation(
    db: Session,
    *,
    payment: Payment,
    confirmed_at: datetime,
) -> None:
    """Ensure unique_amount remains reserved for 24h after expiry/confirmation (FR-07)."""
    cooldown = timedelta(hours=get_settings().reservation_cooldown_hours)
    min_release_at = max(ensure_utc(payment.expires_at), ensure_utc(confirmed_at)) + cooldown

    existing = db.scalar(
        select(AmountReservation).where(AmountReservation.payment_id == payment.id)
    )
    if existing is not None:
        if ensure_utc(existing.release_at) < min_release_at:
            existing.release_at = min_release_at
    else:
        # Only re-insert if the slot is not currently held by another newer payment
        slot_taken = db.scalar(
            select(AmountReservation.id).where(
                AmountReservation.card_id == payment.card_id,
                AmountReservation.unique_amount == payment.unique_amount,
            )
        )
        if slot_taken is None:
            db.add(
                AmountReservation(
                    card_id=payment.card_id,
                    unique_amount=payment.unique_amount,
                    payment_id=payment.id,
                    release_at=min_release_at,
                )
            )


def _atomically_confirm_pair(
    db: Session,
    *,
    deposit: Deposit,
    payment: Payment,
    confirmed_at: datetime,
) -> bool:
    """Atomically bind 1 deposit <-> 1 payment on BOTH rows (FR-15, FR-17)."""
    try:
        claimed_deposit = db.execute(
            update(Deposit)
            .where(
                Deposit.id == deposit.id,
                Deposit.status == DepositStatus.UNMATCHED.value,
                Deposit.payment_id.is_(None),
            )
            .values(
                status=DepositStatus.MATCHED.value,
                payment_id=payment.id,
                card_id=payment.card_id,
            ),
            execution_options={"synchronize_session": False},
        )
        if int(claimed_deposit.rowcount or 0) != 1:
            return False

        updated_payment = db.execute(
            update(Payment)
            .where(
                Payment.id == payment.id,
                Payment.deposit_id.is_(None),
                Payment.status.in_([PaymentStatus.PENDING.value, PaymentStatus.EXPIRED.value]),
            )
            .values(
                status=PaymentStatus.CONFIRMED.value,
                confirmed_at=confirmed_at,
                deposit_id=deposit.id,
            ),
            execution_options={"synchronize_session": False},
        )
        if int(updated_payment.rowcount or 0) != 1:
            return False
    except IntegrityError:
        return False

    deposit.status = DepositStatus.MATCHED.value
    deposit.payment_id = payment.id
    deposit.card_id = payment.card_id
    _ensure_post_confirmation_reservation(db, payment=payment, confirmed_at=confirmed_at)
    return True


def ingest_sms_and_match(
    db: Session,
    *,
    seller: Seller,
    raw_text: str,
    sender: str | None = None,
    received_at: datetime | None = None,
    on_payment_confirmed: PaymentConfirmedHook | None = None,
) -> SmsIngestResult:
    """Parse incoming bank SMS, enforce FR-12 idempotency, and run FR-13..17 matching."""
    received_utc = ensure_utc(received_at) if received_at else utc_now()
    parsed = parse_bank_sms(raw_text, received_at=received_utc, sender=sender)

    # FR-34: Optional bank SMS shortcode whitelist enforcement for Android forwarder phase
    if get_settings().enforce_bank_sender_whitelist and not is_sender_allowed(sender):
        parsed = ParsedSMS(
            is_deposit=False,
            ignore_reason="untrusted_sender",
            bank=parsed.bank,
        )

    # For FR-12 idempotency: when SMS contains an explicit timestamp, hash text + sms_time;
    # otherwise hash text + received minute bucket so retries are deduplicated.
    dedup_sms_time = (
        parsed.sms_time
        if parsed.time_precision in (TimePrecision.SECOND, TimePrecision.MINUTE)
        else None
    )
    dedup_hash = compute_sms_dedup_hash(
        seller_id=seller.id,
        raw_text=raw_text,
        sms_time=dedup_sms_time,
        received_at=received_utc,
    )

    existing = db.scalar(
        select(Deposit).where(
            Deposit.seller_id == seller.id,
            Deposit.dedup_hash == dedup_hash,
        )
    )
    if existing is None and dedup_sms_time is None:
        # FR-12: Sliding window dedup for untimed SMS retries crossing a minute boundary
        window = timedelta(minutes=UNTIMED_SMS_DEDUP_WINDOW_MINUTES)
        norm_incoming = normalize_persian_text(raw_text)
        recent = db.scalars(
            select(Deposit).where(
                Deposit.seller_id == seller.id,
                Deposit.received_at >= received_utc - window,
                Deposit.received_at <= received_utc + window,
            )
        ).all()
        for candidate in recent:
            if normalize_persian_text(candidate.raw_text) == norm_incoming:
                existing = candidate
                break

    if existing is not None:
        matched_payment = db.get(Payment, existing.payment_id) if existing.payment_id else None
        return SmsIngestResult(
            deposit=existing,
            duplicate=True,
            matched_payment=matched_payment,
            parsed=parsed,
        )

    # FR-11: Non-deposit SMS (withdrawal, OTP, promotional, etc.)
    if not parsed.is_deposit:
        deposit = Deposit(
            seller_id=seller.id,
            amount=0,
            bank=parsed.bank,
            sms_time=None,
            received_at=received_utc,
            raw_text=raw_text,
            dedup_hash=dedup_hash,
            status=DepositStatus.IGNORED.value,
        )
        db.add(deposit)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            winner = db.scalar(
                select(Deposit).where(
                    Deposit.seller_id == seller.id,
                    Deposit.dedup_hash == dedup_hash,
                )
            )
            assert winner is not None
            return SmsIngestResult(deposit=winner, duplicate=True, parsed=parsed)
        db.refresh(deposit)
        return SmsIngestResult(deposit=deposit, duplicate=False, parsed=parsed)

    # Valid deposit SMS -> persist and attempt deterministic matching
    assert parsed.amount_toman is not None
    deposit = Deposit(
        seller_id=seller.id,
        amount=parsed.amount_toman,
        last4=parsed.last4,
        bank=parsed.bank,
        sms_time=parsed.sms_time,
        received_at=received_utc,
        tracking_no=parsed.tracking_no,
        raw_text=raw_text,
        dedup_hash=dedup_hash,
        status=DepositStatus.UNMATCHED.value,
    )
    db.add(deposit)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        winner = db.scalar(
            select(Deposit).where(
                Deposit.seller_id == seller.id,
                Deposit.dedup_hash == dedup_hash,
            )
        )
        assert winner is not None
        matched_payment = db.get(Payment, winner.payment_id) if winner.payment_id else None
        return SmsIngestResult(
            deposit=winner,
            duplicate=True,
            matched_payment=matched_payment,
            parsed=parsed,
        )

    # FR-33: Unreadable timestamp or non-exact Rial amount -> manual review queue
    if (
        parsed.time_precision == TimePrecision.UNREADABLE
        or parsed.sms_time is None
        or not parsed.has_exact_toman
    ):
        db.commit()
        db.refresh(deposit)
        return SmsIngestResult(deposit=deposit, duplicate=False, parsed=parsed, candidate_count=0)

    seller_cards = list(db.scalars(select(Card).where(Card.seller_id == seller.id)).all())
    candidate_cards = _resolve_candidate_cards(seller_cards, parsed.last4, bank=parsed.bank)
    if not candidate_cards:
        db.commit()
        db.refresh(deposit)
        return SmsIngestResult(deposit=deposit, duplicate=False, parsed=parsed, candidate_count=0)

    if len(candidate_cards) == 1:
        deposit.card_id = candidate_cards[0].id

    candidate_card_ids = [card.id for card in candidate_cards]
    for cid in candidate_card_ids:
        expire_overdue_payments(db, now=received_utc, card_id=cid)

    raw_candidates = list(
        db.scalars(
            select(Payment).where(
                Payment.card_id.in_(candidate_card_ids),
                Payment.unique_amount == deposit.amount,
                Payment.status.in_([PaymentStatus.PENDING.value, PaymentStatus.EXPIRED.value]),
                Payment.deposit_id.is_(None),
            )
        ).all()
    )

    late_hours = get_settings().reservation_cooldown_hours
    valid_candidates = [
        p
        for p in raw_candidates
        if _is_within_payment_window(
            deposit_time=parsed.sms_time,
            received_at=received_utc,
            payment=p,
            time_precision=parsed.time_precision,
            late_sms_max_hours=late_hours,
        )
    ]

    matched_payment: Payment | None = None
    if len(valid_candidates) == 1:
        target = valid_candidates[0]
        confirmed_at = received_utc
        if _atomically_confirm_pair(
            db,
            deposit=deposit,
            payment=target,
            confirmed_at=confirmed_at,
        ):
            matched_payment = target

    try:
        db.commit()
    except IntegrityError:
        # Another concurrent transaction claimed the payment; keep deposit unmatched cleanly
        db.rollback()
        deposit = Deposit(
            seller_id=seller.id,
            card_id=candidate_cards[0].id if len(candidate_cards) == 1 else None,
            amount=parsed.amount_toman,
            last4=parsed.last4,
            bank=parsed.bank,
            sms_time=parsed.sms_time,
            received_at=received_utc,
            tracking_no=parsed.tracking_no,
            raw_text=raw_text,
            dedup_hash=dedup_hash,
            status=DepositStatus.UNMATCHED.value,
        )
        db.add(deposit)
        db.commit()
        db.refresh(deposit)
        return SmsIngestResult(
            deposit=deposit,
            duplicate=False,
            matched_payment=None,
            parsed=parsed,
            candidate_count=len(valid_candidates),
        )

    db.refresh(deposit)
    if matched_payment is not None:
        db.refresh(matched_payment)
        if on_payment_confirmed is not None:
            on_payment_confirmed(db, matched_payment)

    return SmsIngestResult(
        deposit=deposit,
        duplicate=False,
        matched_payment=matched_payment,
        parsed=parsed,
        candidate_count=len(valid_candidates),
    )


def assign_deposit_manually(
    db: Session,
    *,
    seller: Seller,
    deposit_id: str,
    payment_id: str,
    on_payment_confirmed: PaymentConfirmedHook | None = None,
) -> tuple[Deposit, Payment]:
    """Manually assign an unmatched deposit to a pending or expired payment (FR-17, FR-18)."""
    deposit = db.scalar(
        select(Deposit).where(Deposit.id == deposit_id, Deposit.seller_id == seller.id)
    )
    if deposit is None:
        raise DepositNotFoundError("واریز مورد نظر یافت نشد")
    if deposit.status != DepositStatus.UNMATCHED.value or deposit.payment_id is not None:
        raise DepositStateError("فقط واریزهای در صف بررسی دستی قابل تخصیص هستند")

    payment = db.scalar(
        select(Payment)
        .join(Store, Store.id == Payment.store_id)
        .where(Payment.id == payment_id, Store.seller_id == seller.id)
    )
    if payment is None:
        raise PaymentNotFoundError("پرداخت مورد نظر یافت نشد")

    expire_overdue_payments(db, payment_id=payment.id)
    db.refresh(payment)

    if (
        payment.status not in (PaymentStatus.PENDING.value, PaymentStatus.EXPIRED.value)
        or payment.deposit_id is not None
    ):
        raise PaymentStateError("این پرداخت قبلاً تأیید یا به واریز دیگری تخصیص داده شده است")

    confirmed_at = utc_now()
    ok = _atomically_confirm_pair(
        db,
        deposit=deposit,
        payment=payment,
        confirmed_at=confirmed_at,
    )
    if not ok:
        db.rollback()
        raise PaymentStateError("تخصیص انجام نشد؛ پرداخت توسط درخواست دیگری تأیید شده است")

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise PaymentStateError("قید یک‌به‌یک بین واریز و پرداخت نقض شد") from exc

    db.refresh(deposit)
    db.refresh(payment)
    if on_payment_confirmed is not None:
        on_payment_confirmed(db, payment)
    return deposit, payment


def reject_deposit(
    db: Session,
    *,
    seller: Seller,
    deposit_id: str,
) -> Deposit:
    """Reject an unmatched deposit in the manual review queue (FR-18)."""
    deposit = db.scalar(
        select(Deposit).where(Deposit.id == deposit_id, Deposit.seller_id == seller.id)
    )
    if deposit is None:
        raise DepositNotFoundError("واریز مورد نظر یافت نشد")
    if deposit.status != DepositStatus.UNMATCHED.value or deposit.payment_id is not None:
        raise DepositStateError("فقط واریزهای در صف بررسی دستی قابل رد کردن هستند")

    deposit.status = DepositStatus.REJECTED.value
    db.commit()
    db.refresh(deposit)
    return deposit
