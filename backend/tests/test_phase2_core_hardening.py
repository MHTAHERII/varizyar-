"""Phase 2 TDD hardening tests (FR-07, FR-12, FR-14, FR-17, FR-34, NFR-05)."""

import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import httpx
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.security import (
    encrypt_secret,
    generate_api_key,
    generate_webhook_secret,
    hash_password,
)
from app.db.base import Base
from app.models import (
    AmountReservation,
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
from app.services.matching_service import (
    DepositStateError,
    PaymentStateError,
    assign_deposit_manually,
    ingest_sms_and_match,
)
from app.services.payment_service import (
    NoAvailableUniqueAmountError,
    create_or_get_payment,
)
from app.services.sms_parser import is_sender_allowed
from app.services.webhook_service import deliver_webhook_attempt, process_due_webhook_retries

VALID_MELLI_CARD = "6037991122334455"


def _seed_entities(db: Session, mobile: str = "09129990001") -> tuple[Seller, Card, Store]:
    seller = Seller(mobile=mobile, password_hash=hash_password("Pass123456!"))
    db.add(seller)
    db.flush()

    card = Card(
        seller_id=seller.id,
        card_number_encrypted=encrypt_secret(VALID_MELLI_CARD),
        holder_name="تست هسته",
        bank="ملی",
        last4="4455",
        account_last4="7890",
    )
    db.add(card)
    db.flush()

    _, key_hash, key_prefix = generate_api_key()
    store = Store(
        seller_id=seller.id,
        card_id=card.id,
        name="فروشگاه تست",
        api_key_hash=key_hash,
        api_key_prefix=key_prefix,
        webhook_url="http://shop.test/?wc-api=varizyar",
        webhook_secret_encrypted=encrypt_secret(generate_webhook_secret()),
        expiry_minutes=30,
    )
    db.add(store)
    db.commit()
    return seller, card, store


def _make_wal_session_factory(tmp_path, db_name: str):
    db_file = tmp_path / db_name
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )

    @event.listens_for(engine, "connect")
    def _sqlite_pragmas(dbapi_connection, _record):
        cur = dbapi_connection.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA busy_timeout=30000")
        cur.close()

    Base.metadata.create_all(bind=engine)
    return engine, sessionmaker(bind=engine, autocommit=False, autoflush=False)


def test_untimed_duplicate_sms_deduplicates_across_minute_boundary(db_session: Session):
    """FR-12: Retrying an untimed SMS 2s later across a minute boundary must deduplicate."""
    seller, _, _ = _seed_entities(db_session, "09129990001")
    raw_sms = "بانک ملی\nواریز: 5,001,370 ریال\nبه کارت: ****4455"

    t1 = datetime(2026, 12, 31, 10, 0, 59, tzinfo=UTC)
    t2 = datetime(2026, 12, 31, 10, 1, 1, tzinfo=UTC)  # 2 seconds later, new minute!

    first = ingest_sms_and_match(db_session, seller=seller, raw_text=raw_sms, received_at=t1)
    second = ingest_sms_and_match(db_session, seller=seller, raw_text=raw_sms, received_at=t2)

    assert first.duplicate is False
    assert second.duplicate is True
    assert second.deposit.id == first.deposit.id

    total_deposits = db_session.scalars(select(Deposit).where(Deposit.seller_id == seller.id)).all()
    assert len(total_deposits) == 1


def test_confirmed_payment_holds_24h_cooldown_and_deterministic_confirmed_at(db_session: Session):
    """FR-07: Confirmed payment keeps unique_amount reserved for 24h after confirmation."""
    seller, card, store = _seed_entities(db_session, "09129990002")
    t_created = datetime(2026, 12, 31, 10, 30, 0, tzinfo=UTC)  # 14:00 Tehran

    payment = create_or_get_payment(
        db_session, store=store, base_amount=200_000, order_ref="CONF-LOCK", now=t_created
    ).payment
    locked_unique = payment.unique_amount

    # Confirm via late SMS arriving 10 hours later (deposit was on time at 14:15 Tehran)
    t_confirmed = t_created + timedelta(hours=10)
    sms = (
        f"بانک ملی ایران\nواریز: {locked_unique * 10:,} ریال\n"
        f"به کارت: 6037****4455\n1405/10/10 14:15:00"
    )
    res = ingest_sms_and_match(db_session, seller=seller, raw_text=sms, received_at=t_confirmed)
    assert res.matched_payment is not None
    assert res.matched_payment.id == payment.id
    assert res.matched_payment.confirmed_at == t_confirmed

    # Fill all other 998 offsets for base_amount=200_000 up to t_confirmed + 24h
    for offset in range(1, 1000):
        candidate = 200_000 + offset
        if candidate == locked_unique:
            continue
        p = Payment(
            store_id=store.id,
            card_id=card.id,
            order_ref=f"FILL-C-{offset}",
            base_amount=200_000,
            unique_amount=candidate,
            status=PaymentStatus.PENDING.value,
            created_at=t_confirmed,
            expires_at=t_confirmed + timedelta(minutes=30),
        )
        db_session.add(p)
        db_session.flush()
        db_session.add(
            AmountReservation(
                card_id=card.id,
                unique_amount=candidate,
                payment_id=p.id,
                release_at=t_confirmed + timedelta(hours=30),
            )
        )
    db_session.commit()

    # 23 hours after confirmation, locked_unique MUST still be unavailable!
    try:
        create_or_get_payment(
            db_session,
            store=store,
            base_amount=200_000,
            order_ref="TOO-EARLY",
            now=t_confirmed + timedelta(hours=23),
        )
        raise AssertionError("Expected NoAvailableUniqueAmountError during 24h cooldown")
    except NoAvailableUniqueAmountError:
        pass

    # 24h + 1m after confirmation, ONLY locked_unique is freed and re-allocated cleanly!
    freed = create_or_get_payment(
        db_session,
        store=store,
        base_amount=200_000,
        order_ref="AFTER-24H",
        now=t_confirmed + timedelta(hours=24, minutes=1),
    )
    assert freed.created is True
    assert freed.payment.unique_amount == locked_unique


def test_deposit_before_payment_creation_never_matches_even_if_sms_received_in_window(
    db_session: Session,
):
    """FR-14: Matching MUST check deposit time (sms_time), NEVER received_at."""
    seller, _, store = _seed_entities(db_session, "09129990003")
    # Payment created at 14:00 Tehran (10:30 UTC), expires 14:30 Tehran (11:00 UTC)
    t_created = datetime(2026, 12, 31, 10, 30, 0, tzinfo=UTC)
    payment = create_or_get_payment(
        db_session, store=store, base_amount=400_000, order_ref="PRE-DEP", now=t_created
    ).payment

    # Deposit occurred at 13:50 Tehran (10 min BEFORE order existed),
    # even though SMS arrived at 14:10 Tehran (inside window!)
    sms = (
        f"بانک ملی\nواریز: {payment.unique_amount * 10:,} ریال\n"
        f"به کارت: ****4455\n1405/10/10 13:50:00"
    )
    res = ingest_sms_and_match(
        db_session,
        seller=seller,
        raw_text=sms,
        received_at=datetime(2026, 12, 31, 10, 40, 0, tzinfo=UTC),
    )
    assert res.matched_payment is None
    assert res.deposit.status == DepositStatus.UNMATCHED.value


def test_concurrent_manual_assign_same_deposit_to_multiple_payments_is_strictly_1_to_1(tmp_path):
    """FR-17: Concurrent assign of 1 deposit across 6 payments confirms EXACTLY 1 payment."""
    engine, SessionFactory = _make_wal_session_factory(tmp_path, "conc_dep_to_pays.db")
    try:
        with SessionFactory() as seed_db:
            seller, _, store = _seed_entities(seed_db, "09129990004")
            payment_ids = [
                create_or_get_payment(
                    seed_db, store=store, base_amount=100_000, order_ref=f"P-{i}"
                ).payment.id
                for i in range(6)
            ]
            dep = ingest_sms_and_match(
                seed_db,
                seller=seller,
                raw_text="بانک ملی\nواریز: 1,000,000 ریال\nبه کارت: ****4455",
            ).deposit
            seller_id = seller.id
            dep_id = dep.id

        barrier = threading.Barrier(6)

        def worker(pid: str) -> str:
            with SessionFactory() as s:
                seller_obj = s.get(Seller, seller_id)
                assert seller_obj is not None
                barrier.wait()
                try:
                    assign_deposit_manually(s, seller=seller_obj, deposit_id=dep_id, payment_id=pid)
                    return "ok"
                except (DepositStateError, PaymentStateError):
                    return "conflict"

        with ThreadPoolExecutor(max_workers=6) as pool:
            outcomes = list(pool.map(worker, payment_ids))

        assert outcomes.count("ok") == 1, f"Expected exactly 1 winner, got {outcomes}"
        assert outcomes.count("conflict") == 5

        with SessionFactory() as check_db:
            confirmed = check_db.scalars(
                select(Payment).where(Payment.status == PaymentStatus.CONFIRMED.value)
            ).all()
            assert len(confirmed) == 1
            assert confirmed[0].deposit_id == dep_id
            db_dep = check_db.get(Deposit, dep_id)
            assert db_dep is not None
            assert db_dep.status == DepositStatus.MATCHED.value
            assert db_dep.payment_id == confirmed[0].id
    finally:
        engine.dispose()


def test_concurrent_manual_assign_multiple_deposits_to_same_payment_is_strictly_1_to_1(tmp_path):
    """FR-17: Concurrent assign of 6 deposits to 1 payment matches EXACTLY 1 deposit."""
    engine, SessionFactory = _make_wal_session_factory(tmp_path, "conc_deps_to_pay.db")
    try:
        with SessionFactory() as seed_db:
            seller, _, store = _seed_entities(seed_db, "09129990005")
            pay = create_or_get_payment(
                seed_db, store=store, base_amount=150_000, order_ref="SINGLE-TARGET"
            ).payment
            dep_ids = [
                ingest_sms_and_match(
                    seed_db,
                    seller=seller,
                    raw_text=f"بانک ملی\nواریز: {(1_400_000 + i * 100):,} ریال\nبه کارت: ****4455",
                ).deposit.id
                for i in range(6)
            ]
            seller_id = seller.id
            pay_id = pay.id

        barrier = threading.Barrier(6)

        def worker(did: str) -> str:
            with SessionFactory() as s:
                seller_obj = s.get(Seller, seller_id)
                assert seller_obj is not None
                barrier.wait()
                try:
                    assign_deposit_manually(s, seller=seller_obj, deposit_id=did, payment_id=pay_id)
                    return "ok"
                except (DepositStateError, PaymentStateError):
                    return "conflict"

        with ThreadPoolExecutor(max_workers=6) as pool:
            outcomes = list(pool.map(worker, dep_ids))

        assert outcomes.count("ok") == 1, f"Expected exactly 1 winner, got {outcomes}"
        assert outcomes.count("conflict") == 5

        with SessionFactory() as check_db:
            matched_deps = check_db.scalars(
                select(Deposit).where(Deposit.status == DepositStatus.MATCHED.value)
            ).all()
            unmatched_deps = check_db.scalars(
                select(Deposit).where(Deposit.status == DepositStatus.UNMATCHED.value)
            ).all()
            assert len(matched_deps) == 1
            assert len(unmatched_deps) == 5
            db_pay = check_db.get(Payment, pay_id)
            assert db_pay is not None
            assert db_pay.deposit_id == matched_deps[0].id
    finally:
        engine.dispose()


def test_concurrent_webhook_retry_workers_deliver_exactly_once(tmp_path):
    """NFR-05: Two+ stateless instances polling due retries never double-send a webhook."""
    engine, SessionFactory = _make_wal_session_factory(tmp_path, "conc_wh_retries.db")
    try:
        t0 = datetime(2026, 12, 31, 12, 0, 0, tzinfo=UTC)
        with SessionFactory() as seed_db:
            _, _, store = _seed_entities(seed_db, "09129990006")
            pay = create_or_get_payment(
                seed_db, store=store, base_amount=100_000, order_ref="WH-CONC", now=t0
            ).payment
            pay.status = PaymentStatus.CONFIRMED.value
            pay.confirmed_at = t0
            seed_db.commit()

            deliver_webhook_attempt(
                seed_db,
                payment=pay,
                attempt=1,
                now=t0,
                http_post=lambda u, b, h, to: httpx.Response(503, text="down"),
            )
            pay_id = pay.id

        post_count = 0
        count_lock = threading.Lock()
        barrier = threading.Barrier(6)

        def fake_ok_post(url: str, content: bytes, headers: dict[str, str], timeout: float):
            nonlocal post_count
            with count_lock:
                post_count += 1
            return httpx.Response(200, text="ok")

        def worker(_idx: int) -> int:
            with SessionFactory() as s:
                barrier.wait()
                sent = process_due_webhook_retries(
                    s,
                    now=t0 + timedelta(minutes=2),
                    http_post=fake_ok_post,
                )
                return len(sent)

        with ThreadPoolExecutor(max_workers=6) as pool:
            counts = list(pool.map(worker, range(6)))

        assert post_count == 1, f"Expected 1 HTTP post across 6 stateless workers, got {post_count}"
        assert sum(counts) == 1

        with SessionFactory() as check_db:
            deliveries = check_db.scalars(
                select(WebhookDelivery).where(WebhookDelivery.payment_id == pay_id)
            ).all()
            assert len(deliveries) == 2
            assert deliveries[-1].status == WebhookStatus.DELIVERED.value
    finally:
        engine.dispose()


def test_bank_sender_whitelist_helper():
    """FR-34: Android-phase sender filter accepts bank shortcodes and rejects personal numbers."""
    assert is_sender_allowed("BMI") is True
    assert is_sender_allowed("BankMellat") is True
    assert is_sender_allowed("982000017") is True
    assert is_sender_allowed("BluBank") is True
    assert is_sender_allowed("09123456789") is False
    assert is_sender_allowed("+989123456789") is False
    assert is_sender_allowed("") is False
    assert is_sender_allowed(None) is False
