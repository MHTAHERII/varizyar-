import json
import logging
from collections.abc import Callable
from datetime import datetime, timedelta

import httpx
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import decrypt_secret, ensure_utc, sign_webhook_payload, utc_now
from app.db.session import SessionLocal
from app.models import Payment, PaymentStatus, Store, WebhookDelivery, WebhookStatus

logger = logging.getLogger(__name__)

# FR-20: Up to 5 retries after the initial attempt (total 6 attempts)
RETRY_DELAYS_MINUTES: tuple[int, ...] = (1, 5, 15, 30, 60)
MAX_WEBHOOK_ATTEMPTS: int = 1 + len(RETRY_DELAYS_MINUTES)  # 6
MAX_ERROR_LENGTH: int = 500

HttpPostCallable = Callable[[str, bytes, dict[str, str], float], httpx.Response]


def _default_http_post(
    url: str,
    content: bytes,
    headers: dict[str, str],
    timeout: float,
) -> httpx.Response:
    with httpx.Client(timeout=timeout, follow_redirects=False) as client:
        return client.post(url, content=content, headers=headers)


def build_webhook_payload(payment: Payment) -> bytes:
    """Serialize canonical JSON bytes for FR-19 webhook payload."""
    confirmed_at = ensure_utc(payment.confirmed_at) if payment.confirmed_at else utc_now()
    body = {
        "event": "payment.confirmed",
        "payment_id": payment.id,
        "order_ref": payment.order_ref,
        "base_amount": payment.base_amount,
        "amount": payment.unique_amount,
        "confirmed_at": confirmed_at.isoformat(),
    }
    return json.dumps(body, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode(
        "utf-8"
    )


def _compute_next_retry_at(attempt: int, now: datetime) -> datetime | None:
    """Return next retry timestamp for failed attempt (1..5), or None once attempt 6 fails."""
    if attempt < 1 or attempt > len(RETRY_DELAYS_MINUTES):
        return None
    delay_minutes = RETRY_DELAYS_MINUTES[attempt - 1]
    return now + timedelta(minutes=delay_minutes)


def _truncate_error(msg: str | None) -> str | None:
    if not msg:
        return None
    cleaned = msg.strip()
    if len(cleaned) <= MAX_ERROR_LENGTH:
        return cleaned
    return cleaned[: MAX_ERROR_LENGTH - 3] + "..."


def deliver_webhook_attempt(
    db: Session,
    *,
    payment: Payment,
    attempt: int = 1,
    now: datetime | None = None,
    http_post: HttpPostCallable | None = None,
) -> WebhookDelivery | None:
    """Send a single signed HMAC-SHA256 webhook attempt and persist WebhookDelivery (FR-19, FR-20).

    Returns None when store has no webhook_url configured or payment is not confirmed.
    Idempotency guard (NFR-04): if a delivered WebhookDelivery already exists for this payment,
    returns it without resending.
    """
    if payment.status != PaymentStatus.CONFIRMED.value:
        return None

    already_delivered = db.scalar(
        select(WebhookDelivery).where(
            WebhookDelivery.payment_id == payment.id,
            WebhookDelivery.status == WebhookStatus.DELIVERED.value,
        )
    )
    if already_delivered is not None:
        return already_delivered

    store = db.get(Store, payment.store_id)
    if store is None or not store.webhook_url or not store.webhook_url.strip():
        return None

    webhook_secret = decrypt_secret(store.webhook_secret_encrypted)
    if not webhook_secret:
        logger.error("Store %s has empty webhook secret; refusing unsigned dispatch", store.id)
        return None

    sent_at = ensure_utc(now) if now else utc_now()
    payload_bytes = build_webhook_payload(payment)
    signature = sign_webhook_payload(payload_bytes, webhook_secret)

    delivery = WebhookDelivery(
        payment_id=payment.id,
        attempt=attempt,
        status=WebhookStatus.PENDING.value,
        sent_at=sent_at,
    )
    db.add(delivery)
    db.flush()

    headers = {
        "Content-Type": "application/json; charset=utf-8",
        "User-Agent": "VarizYar-Webhook/1.0",
        "X-VarizYar-Event": "payment.confirmed",
        "X-VarizYar-Delivery-Id": delivery.id,
        "X-VarizYar-Timestamp": str(int(sent_at.timestamp())),
        "X-VarizYar-Signature": signature,
    }

    poster = http_post or _default_http_post
    timeout = get_settings().webhook_timeout_seconds

    try:
        response = poster(store.webhook_url.strip(), payload_bytes, headers, timeout)
        delivery.response_code = response.status_code
        if 200 <= response.status_code < 300:
            delivery.status = WebhookStatus.DELIVERED.value
            delivery.next_retry_at = None
            delivery.error_message = None
        else:
            delivery.status = WebhookStatus.FAILED.value
            delivery.next_retry_at = _compute_next_retry_at(attempt, sent_at)
            delivery.error_message = _truncate_error(
                f"HTTP {response.status_code}: {response.text}"
            )
    except Exception as exc:
        delivery.status = WebhookStatus.FAILED.value
        delivery.response_code = None
        delivery.next_retry_at = _compute_next_retry_at(attempt, sent_at)
        delivery.error_message = _truncate_error(f"{type(exc).__name__}: {exc}")

    db.commit()
    db.refresh(delivery)
    return delivery


def dispatch_initial_webhook_in_background(
    payment_id: str,
    *,
    session_factory: Callable[[], Session] = SessionLocal,
    http_post: HttpPostCallable | None = None,
) -> None:
    """Safe background task entrypoint opening its own DB session (python-code-review §1)."""
    db = session_factory()
    try:
        payment = db.get(Payment, payment_id)
        if payment is None:
            return
        deliver_webhook_attempt(db, payment=payment, attempt=1, http_post=http_post)
    except Exception:
        logger.exception("Unhandled error dispatching initial webhook for payment %s", payment_id)
        db.rollback()
    finally:
        db.close()


def process_due_webhook_retries(
    db: Session,
    *,
    now: datetime | None = None,
    limit: int = 50,
    http_post: HttpPostCallable | None = None,
) -> list[WebhookDelivery]:
    """Claim and execute all due webhook retries atomically (FR-20, stateless NFR-05)."""
    current_time = ensure_utc(now) if now else utc_now()

    due_rows = list(
        db.scalars(
            select(WebhookDelivery)
            .where(
                WebhookDelivery.status == WebhookStatus.FAILED.value,
                WebhookDelivery.next_retry_at.is_not(None),
                WebhookDelivery.next_retry_at <= current_time,
                WebhookDelivery.attempt < MAX_WEBHOOK_ATTEMPTS,
            )
            .order_by(WebhookDelivery.next_retry_at.asc())
            .limit(limit)
        ).all()
    )

    results: list[WebhookDelivery] = []
    for prev_delivery in due_rows:
        # Atomically claim this retry slot so multiple stateless API instances never double-send
        claimed = db.execute(
            update(WebhookDelivery)
            .where(
                WebhookDelivery.id == prev_delivery.id,
                WebhookDelivery.next_retry_at.is_not(None),
            )
            .values(next_retry_at=None),
            execution_options={"synchronize_session": False},
        )
        db.commit()
        if int(claimed.rowcount or 0) != 1:
            continue

        payment = db.get(Payment, prev_delivery.payment_id)
        if payment is None:
            continue

        next_attempt = prev_delivery.attempt + 1
        new_delivery = deliver_webhook_attempt(
            db,
            payment=payment,
            attempt=next_attempt,
            now=current_time,
            http_post=http_post,
        )
        if new_delivery is not None:
            results.append(new_delivery)

    return results
