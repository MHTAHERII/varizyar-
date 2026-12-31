from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.core.security import (
    encrypt_secret,
    generate_api_key,
    generate_webhook_secret,
    hash_password,
)
from app.db.base import Base
from app.models import AmountReservation, Card, Payment, PaymentStatus, Seller, Store
from app.services.payment_service import (
    NoAvailableUniqueAmountError,
    OrderRefAmountConflictError,
    create_or_get_payment,
)
from tests.conftest import register_and_get_headers

VALID_MELLI_CARD = "6037991122334455"


def _setup_store(
    client: TestClient,
    mobile: str = "09124444441",
    store_name: str = "فروشگاه اصلی",
) -> tuple[dict[str, str], str, str, str]:
    headers, _ = register_and_get_headers(client, mobile)
    card_resp = client.post(
        "/api/v1/cards",
        headers=headers,
        json={
            "card_number": VALID_MELLI_CARD,
            "holder_name": "مهدی محمدی",
            "account_last4": "7890",
        },
    )
    assert card_resp.status_code == 201
    card_id = card_resp.json()["id"]

    store_resp = client.post(
        "/api/v1/stores",
        headers=headers,
        json={"name": store_name, "card_id": card_id, "expiry_minutes": 30},
    )
    assert store_resp.status_code == 201
    store_data = store_resp.json()
    return headers, card_id, store_data["id"], store_data["api_key"]


def test_create_payment_and_store_query(client: TestClient):
    seller_headers, card_id, store_id, api_key = _setup_store(client)

    resp = client.post(
        "/api/v1/payments",
        headers={"X-API-Key": api_key},
        json={"amount": 500_000, "order_ref": "WC-1001"},
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["order_ref"] == "WC-1001"
    assert data["base_amount"] == 500_000
    assert 500_001 <= data["unique_amount"] <= 500_999
    assert data["unique_amount_rial"] == data["unique_amount"] * 10
    assert data["card_number"] == VALID_MELLI_CARD
    assert data["holder_name"] == "مهدی محمدی"
    assert data["status"] == "pending"

    # Store queries status with its API key (FR-21)
    status_resp = client.get(f"/api/v1/payments/{data['id']}", headers={"X-API-Key": api_key})
    assert status_resp.status_code == 200
    assert status_resp.json()["id"] == data["id"]

    # Another store cannot read this payment
    _, _, _, other_api_key = _setup_store(client, mobile="09124444442", store_name="فروشگاه دوم")
    assert (
        client.get(
            f"/api/v1/payments/{data['id']}", headers={"X-API-Key": other_api_key}
        ).status_code
        == 404
    )

    # Seller lists payments and today stats (FR-22, FR-25)
    listed = client.get("/api/v1/payments", headers=seller_headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    assert listed.json()[0]["card_last4"] == "4455"

    stats = client.get("/api/v1/payments/stats/today", headers=seller_headers)
    assert stats.status_code == 200
    assert stats.json()["pending_count"] == 1
    assert stats.json()["confirmed_count_today"] == 0


def test_order_ref_idempotency_conflict_and_expiry_recreation(
    client: TestClient, db_session: Session
):
    _, _, store_id, api_key = _setup_store(client, mobile="09124444443")

    # 1. First request -> 201 Created
    first = client.post(
        "/api/v1/payments",
        headers={"X-API-Key": api_key},
        json={"amount": 250_000, "order_ref": "ORD-77"},
    )
    assert first.status_code == 201
    first_data = first.json()

    # 2. Duplicate same order_ref & same amount while pending -> 200 OK, SAME payment (FR-32)
    second = client.post(
        "/api/v1/payments",
        headers={"X-API-Key": api_key},
        json={"amount": 250_000, "order_ref": "ORD-77"},
    )
    assert second.status_code == 200
    assert second.json()["id"] == first_data["id"]
    assert second.json()["unique_amount"] == first_data["unique_amount"]

    # 3. Duplicate same order_ref & DIFFERENT amount -> 409 Conflict (FR-32)
    conflict = client.post(
        "/api/v1/payments",
        headers={"X-API-Key": api_key},
        json={"amount": 300_000, "order_ref": "ORD-77"},
    )
    assert conflict.status_code == 409

    # 4. Expire the first payment -> new request creates a NEW payment (FR-32)
    db_payment = db_session.get(Payment, first_data["id"])
    assert db_payment is not None
    db_payment.expires_at = datetime.now(UTC) - timedelta(minutes=5)
    db_session.commit()

    third = client.post(
        "/api/v1/payments",
        headers={"X-API-Key": api_key},
        json={"amount": 250_000, "order_ref": "ORD-77"},
    )
    assert third.status_code == 201
    third_data = third.json()
    assert third_data["id"] != first_data["id"]
    # FR-07: Old unique_amount is still in 24h cooldown, so new amount MUST differ!
    assert third_data["unique_amount"] != first_data["unique_amount"]


def test_uniqueness_is_per_card_across_multiple_stores_and_24h_cooldown(
    client: TestClient, db_session: Session
):
    seller_headers, card_id, store1_id, api_key_1 = _setup_store(client, mobile="09124444444")
    store2_resp = client.post(
        "/api/v1/stores",
        headers=seller_headers,
        json={"name": "فروشگاه دوم روی همان کارت", "card_id": card_id, "expiry_minutes": 30},
    )
    assert store2_resp.status_code == 201
    store2_id = store2_resp.json()["id"]
    store1 = db_session.get(Store, store1_id)
    store2 = db_session.get(Store, store2_id)
    assert store1 is not None and store2 is not None

    t0 = datetime(2026, 12, 31, 10, 0, 0, tzinfo=UTC)
    # Reserve offsets 1..998 on card_id directly, leaving ONLY offset 999 free!
    dummy_payment = create_or_get_payment(
        db_session, store=store1, base_amount=100_000, order_ref="SEED-0", now=t0
    ).payment
    taken_seed = dummy_payment.unique_amount

    for offset in range(1, 999):
        candidate = 100_000 + offset
        if candidate == taken_seed:
            continue
        p = Payment(
            store_id=store1.id,
            card_id=card_id,
            order_ref=f"FILL-{offset}",
            base_amount=100_000,
            unique_amount=candidate,
            status=PaymentStatus.PENDING.value,
            created_at=t0,
            expires_at=t0 + timedelta(minutes=30),
        )
        db_session.add(p)
        db_session.flush()
        db_session.add(
            AmountReservation(
                card_id=card_id,
                unique_amount=candidate,
                payment_id=p.id,
                release_at=t0 + timedelta(hours=24, minutes=30),
            )
        )
    db_session.commit()

    # Store 2 (sharing card_id!) MUST get the only remaining offset 100_999 (or taken_seed if 999)
    last_res = create_or_get_payment(
        db_session, store=store2, base_amount=100_000, order_ref="LAST-SLOT", now=t0
    )
    assert last_res.created is True
    assert last_res.payment.unique_amount == (100_999 if taken_seed != 100_999 else 100_998)

    # Now all 999 slots are occupied -> MUST raise NoAvailableUniqueAmountError (FR-05)
    with pytest.raises(NoAvailableUniqueAmountError):
        create_or_get_payment(
            db_session, store=store2, base_amount=100_000, order_ref="OVERFLOW", now=t0
        )

    # Even 10 hours after expiry (still within 24h cooldown!), slots MUST remain locked (FR-07)
    with pytest.raises(NoAvailableUniqueAmountError):
        create_or_get_payment(
            db_session,
            store=store2,
            base_amount=100_000,
            order_ref="STILL-LOCKED",
            now=t0 + timedelta(hours=10),
        )

    # After expires_at + 24h (t0 + 24h31m), reservations release and allocation succeeds!
    freed = create_or_get_payment(
        db_session,
        store=store2,
        base_amount=100_000,
        order_ref="AFTER-COOLDOWN",
        now=t0 + timedelta(hours=24, minutes=31),
    )
    assert freed.created is True
    assert 100_001 <= freed.payment.unique_amount <= 100_999


def test_concurrent_unique_amount_allocation_has_zero_duplicates(tmp_path):
    """Verify FR-05 DB unique constraint under concurrent multi-threaded requests."""
    db_file = tmp_path / "concurrent_payments.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )

    @event.listens_for(engine, "connect")
    def _sqlite_pragmas(dbapi_connection, _record):
        cur = dbapi_connection.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA journal_mode=WAL")
        cur.close()

    Base.metadata.create_all(bind=engine)
    SessionFactory = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    with SessionFactory() as seed_db:
        seller = Seller(mobile="09125555555", password_hash=hash_password("Pass123456!"))
        seed_db.add(seller)
        seed_db.flush()
        card = Card(
            seller_id=seller.id,
            card_number_encrypted=encrypt_secret(VALID_MELLI_CARD),
            holder_name="همزمانی",
            bank="ملی",
            last4="4455",
        )
        seed_db.add(card)
        seed_db.flush()
        _, key_hash, key_prefix = generate_api_key()
        store = Store(
            seller_id=seller.id,
            card_id=card.id,
            name="فروشگاه همزمان",
            api_key_hash=key_hash,
            api_key_prefix=key_prefix,
            webhook_secret_encrypted=encrypt_secret(generate_webhook_secret()),
            expiry_minutes=30,
        )
        seed_db.add(store)
        seed_db.commit()
        store_id = store.id

    def worker(idx: int) -> int:
        with SessionFactory() as s:
            st = s.get(Store, store_id)
            assert st is not None
            res = create_or_get_payment(
                s,
                store=st,
                base_amount=500_000,
                order_ref=f"CONC-{idx}",
            )
            return res.payment.unique_amount

    with ThreadPoolExecutor(max_workers=8) as pool:
        amounts = list(pool.map(worker, range(30)))

    assert len(amounts) == 30
    assert len(set(amounts)) == 30, f"Duplicate unique_amount detected: {amounts}"
    engine.dispose()


def test_confirmed_order_ref_conflict_raises(client: TestClient, db_session: Session):
    _, _, store_id, _ = _setup_store(client, mobile="09124444449")
    store = db_session.get(Store, store_id)
    assert store is not None

    res = create_or_get_payment(db_session, store=store, base_amount=100_000, order_ref="CONF-1")
    res.payment.status = PaymentStatus.CONFIRMED.value
    db_session.commit()

    same = create_or_get_payment(db_session, store=store, base_amount=100_000, order_ref="CONF-1")
    assert same.created is False
    assert same.payment.id == res.payment.id

    with pytest.raises(OrderRefAmountConflictError):
        create_or_get_payment(db_session, store=store, base_amount=120_000, order_ref="CONF-1")
