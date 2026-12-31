from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Payment, PaymentStatus
from app.services.matching_service import ingest_sms_and_match
from app.services.payment_service import create_or_get_payment
from tests.conftest import register_and_get_headers

VALID_MELLI_CARD = "6037991122334455"
VALID_MELLAT_CARD = "6104337788991121"


def _bootstrap_seller_environment(
    client: TestClient,
    mobile: str = "09126666661",
    add_second_card: bool = False,
) -> dict:
    headers, seller = register_and_get_headers(client, mobile)
    card1 = client.post(
        "/api/v1/cards",
        headers=headers,
        json={
            "card_number": VALID_MELLI_CARD,
            "holder_name": "سارا کریمی",
            "account_last4": "7890",
        },
    ).json()

    card2 = None
    if add_second_card:
        card2 = client.post(
            "/api/v1/cards",
            headers=headers,
            json={
                "card_number": VALID_MELLAT_CARD,
                "holder_name": "سارا کریمی",
                "account_last4": "3344",
            },
        ).json()

    store = client.post(
        "/api/v1/stores",
        headers=headers,
        json={"name": "فروشگاه سارا", "card_id": card1["id"], "expiry_minutes": 30},
    ).json()

    dev_token = client.post(
        "/api/v1/device-tokens",
        headers=headers,
        json={"name": "گوشی اصلی"},
    ).json()

    return {
        "headers": headers,
        "seller": seller,
        "card1": card1,
        "card2": card2,
        "store": store,
        "api_key": store["api_key"],
        "device_token": dev_token["token"],
        "device_token_id": dev_token["id"],
    }


def test_deterministic_match_happy_path_and_idempotency(client: TestClient):
    env = _bootstrap_seller_environment(client, "09126666661")

    pay_resp = client.post(
        "/api/v1/payments",
        headers={"X-API-Key": env["api_key"]},
        json={"amount": 500_000, "order_ref": "ORDER-101"},
    )
    assert pay_resp.status_code == 201
    payment = pay_resp.json()
    amount_rial = payment["unique_amount"] * 10

    # SMS without explicit time -> uses received_at (FR-33), matches card last4=4455
    sms_text = (
        f"بانک ملی ایران\nواریز: {amount_rial:,} ریال\n"
        f"به کارت: 6037****4455\nمانده: 15,000,000 ریال"
    )
    ingest = client.post(
        "/api/v1/sms/ingest",
        headers={"X-Device-Token": env["device_token"]},
        json={"raw_text": sms_text},
    )
    assert ingest.status_code == 200, ingest.text
    ingest_data = ingest.json()
    assert ingest_data["duplicate"] is False
    assert ingest_data["matched_payment_id"] == payment["id"]
    assert ingest_data["deposit"]["status"] == "matched"
    assert ingest_data["deposit"]["payment_id"] == payment["id"]

    # Payment status is now confirmed
    status_resp = client.get(
        f"/api/v1/payments/{payment['id']}",
        headers={"X-API-Key": env["api_key"]},
    )
    assert status_resp.json()["status"] == "confirmed"
    assert status_resp.json()["confirmed_at"] is not None

    # Today's stats updated (FR-25)
    stats = client.get("/api/v1/payments/stats/today", headers=env["headers"]).json()
    assert stats["confirmed_count_today"] == 1
    assert stats["confirmed_amount_today"] == payment["unique_amount"]

    # Duplicate SMS (FR-12) returns duplicate=True and creates no new deposit
    dup_ingest = client.post(
        "/api/v1/sms/ingest",
        headers={"X-Device-Token": env["device_token"]},
        json={"raw_text": sms_text},
    )
    assert dup_ingest.status_code == 200
    assert dup_ingest.json()["duplicate"] is True
    assert dup_ingest.json()["deposit"]["id"] == ingest_data["deposit"]["id"]


def test_late_arriving_sms_confirms_expired_payment_when_deposit_was_on_time(
    client: TestClient, db_session: Session
):
    """SRS §6 criterion: پیامک دیررسیده‌ی واریز به‌موقع، سفارش درست را تأیید کند."""
    env = _bootstrap_seller_environment(client, "09126666662")

    # Payment created at 1405/10/10 14:00 Tehran (10:30 UTC), expires 14:30 Tehran (11:00 UTC)
    t_created = datetime(2026, 12, 31, 10, 30, 0, tzinfo=UTC)
    store = db_session.get(__import__("app.models", fromlist=["Store"]).Store, env["store"]["id"])
    payment = create_or_get_payment(
        db_session, store=store, base_amount=400_000, order_ref="LATE-SMS-1", now=t_created
    ).payment
    # Mark payment expired (simulating time passing past 14:30 Tehran)
    payment.status = PaymentStatus.EXPIRED.value
    db_session.commit()

    # Customer actually transferred at 14:15 Tehran (within 14:00..14:30!),
    # but seller's phone was off and SMS arrived 6 hours later (20:30 Tehran = 17:00 UTC, < 24h)
    sms_text = (
        f"بانک ملت\nواریز به حساب 1234567890\n"
        f"مبلغ: {payment.unique_amount * 10:,} ریال\n"
        f"تاریخ: 1405/10/10 ساعت: 14:15"
    )
    received_late = datetime(2026, 12, 31, 17, 0, 0, tzinfo=UTC)

    resp = client.post(
        "/api/v1/sms/ingest",
        headers={"X-Device-Token": env["device_token"]},
        json={"raw_text": sms_text, "received_at": received_late.isoformat()},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["matched_payment_id"] == payment.id
    assert body["deposit"]["status"] == "matched"
    # Matched via account_last4=7890!
    assert body["deposit"]["last4"] == "7890"

    db_session.refresh(payment)
    assert payment.status == PaymentStatus.CONFIRMED.value
    assert payment.deposit_id == body["deposit"]["id"]


def test_sms_arriving_after_24h_or_deposit_after_expiry_goes_to_manual_review(
    client: TestClient, db_session: Session
):
    env = _bootstrap_seller_environment(client, "09126666663")
    t_created = datetime(2026, 12, 31, 10, 30, 0, tzinfo=UTC)  # 14:00 Tehran
    store = db_session.get(__import__("app.models", fromlist=["Store"]).Store, env["store"]["id"])
    payment = create_or_get_payment(
        db_session, store=store, base_amount=300_000, order_ref="TOO-LATE", now=t_created
    ).payment

    # Case A: Deposit was on time (14:15), but SMS arrived 25 hours after expiry -> UNMATCHED
    sms_too_late_arrival = (
        f"بانک ملی\nواریز: {payment.unique_amount * 10:,} ریال\n"
        f"به کارت: ****4455\n1405/10/10 14:15:00"
    )
    resp_a = client.post(
        "/api/v1/sms/ingest",
        headers={"X-Device-Token": env["device_token"]},
        json={
            "raw_text": sms_too_late_arrival,
            "received_at": (t_created + timedelta(hours=26)).isoformat(),
        },
    )
    assert resp_a.json()["matched_payment_id"] is None
    assert resp_a.json()["deposit"]["status"] == "unmatched"

    # Case B: Customer deposited AFTER expiry (14:35 Tehran) -> UNMATCHED
    sms_after_expiry = (
        f"بانک ملی\nواریز: {payment.unique_amount * 10:,} ریال\n"
        f"به کارت: ****4455\n1405/10/10 14:35:00"
    )
    resp_b = client.post(
        "/api/v1/sms/ingest",
        headers={"X-Device-Token": env["device_token"]},
        json={
            "raw_text": sms_after_expiry,
            "received_at": (t_created + timedelta(minutes=36)).isoformat(),
        },
    )
    assert resp_b.json()["matched_payment_id"] is None
    assert resp_b.json()["deposit"]["status"] == "unmatched"


def test_minute_precision_matching_when_sms_omits_seconds(client: TestClient, db_session: Session):
    """FR-33: Payment created at 14:25:40, SMS shows 14:25 (no seconds) -> MUST match."""
    env = _bootstrap_seller_environment(client, "09126666664")
    # 1405/10/10 14:25:40 Tehran == 2026-12-31 10:55:40 UTC
    t_created = datetime(2026, 12, 31, 10, 55, 40, tzinfo=UTC)
    store = db_session.get(__import__("app.models", fromlist=["Store"]).Store, env["store"]["id"])
    payment = create_or_get_payment(
        db_session, store=store, base_amount=200_000, order_ref="MIN-PREC", now=t_created
    ).payment

    sms = (
        f"بانک سپه\nواریز وجه به کارت ****4455\n"
        f"مبلغ: {payment.unique_amount * 10:,} ریال\n1405/10/10 14:25"
    )
    resp = client.post(
        "/api/v1/sms/ingest",
        headers={"X-Device-Token": env["device_token"]},
        json={
            "raw_text": sms,
            "received_at": datetime(2026, 12, 31, 10, 56, 0, tzinfo=UTC).isoformat(),
        },
    )
    assert resp.status_code == 200
    assert resp.json()["time_precision"] == "minute"
    assert resp.json()["matched_payment_id"] == payment.id


def test_missing_last4_rule_single_card_vs_multi_card(client: TestClient):
    # Single-card seller: SMS without last4 MUST auto-match (FR-14)
    env_single = _bootstrap_seller_environment(client, "09126666665", add_second_card=False)
    pay1 = client.post(
        "/api/v1/payments",
        headers={"X-API-Key": env_single["api_key"]},
        json={"amount": 150_000, "order_ref": "SINGLE-CARD"},
    ).json()
    sms_no_last4 = f"بلوبانک\n{pay1['unique_amount']:,} تومان به حساب شما واریز شد"
    r1 = client.post(
        "/api/v1/sms/ingest",
        headers={"X-Device-Token": env_single["device_token"]},
        json={"raw_text": sms_no_last4},
    )
    assert r1.json()["matched_payment_id"] == pay1["id"]

    # Multi-card seller: SMS without last4 MUST NOT auto-match -> manual review (FR-14)
    env_multi = _bootstrap_seller_environment(client, "09126666666", add_second_card=True)
    pay2 = client.post(
        "/api/v1/payments",
        headers={"X-API-Key": env_multi["api_key"]},
        json={"amount": 150_000, "order_ref": "MULTI-CARD"},
    ).json()
    sms_no_last4_2 = f"بلوبانک\n{pay2['unique_amount']:,} تومان به حساب شما واریز شد"
    r2 = client.post(
        "/api/v1/sms/ingest",
        headers={"X-Device-Token": env_multi["device_token"]},
        json={"raw_text": sms_no_last4_2},
    )
    assert r2.json()["matched_payment_id"] is None
    assert r2.json()["deposit"]["status"] == "unmatched"


def test_wrong_amount_ambiguous_candidates_and_manual_assign_reject(
    client: TestClient, db_session: Session
):
    env = _bootstrap_seller_environment(client, "09126666667")
    other_headers, _ = register_and_get_headers(client, "09126666668")

    pay = client.post(
        "/api/v1/payments",
        headers={"X-API-Key": env["api_key"]},
        json={"amount": 600_000, "order_ref": "MANUAL-1"},
    ).json()

    # Wrong amount -> goes to unmatched queue, payment stays pending
    wrong_sms = "بانک ملی\nواریز: 6,000,000 ریال\nبه کارت: ****4455"
    ing1 = client.post(
        "/api/v1/sms/ingest",
        headers={"X-Device-Token": env["device_token"]},
        json={"raw_text": wrong_sms},
    ).json()
    dep1_id = ing1["deposit"]["id"]
    assert ing1["matched_payment_id"] is None
    assert ing1["deposit"]["status"] == "unmatched"

    # Unmatched queue lists dep1
    queue = client.get("/api/v1/deposits?status=unmatched", headers=env["headers"]).json()
    assert len(queue) == 1
    assert queue[0]["id"] == dep1_id

    # IDOR: another seller cannot assign or reject dep1
    assert (
        client.post(
            f"/api/v1/deposits/{dep1_id}/assign",
            headers=other_headers,
            json={"payment_id": pay["id"]},
        ).status_code
        == 404
    )
    assert (
        client.post(f"/api/v1/deposits/{dep1_id}/reject", headers=other_headers).status_code == 404
    )

    # Seller manually assigns dep1 to pay -> confirmed!
    assigned = client.post(
        f"/api/v1/deposits/{dep1_id}/assign",
        headers=env["headers"],
        json={"payment_id": pay["id"]},
    )
    assert assigned.status_code == 200, assigned.text
    assert assigned.json()["payment_status"] == "confirmed"
    assert assigned.json()["deposit"]["status"] == "matched"

    # Second wrong-amount deposit cannot be assigned to the already-confirmed payment (FR-17 1:1)
    ing2 = client.post(
        "/api/v1/sms/ingest",
        headers={"X-Device-Token": env["device_token"]},
        json={"raw_text": "بانک ملی\nواریز: 6,100,000 ریال\nبه کارت: ****4455"},
    ).json()
    dep2_id = ing2["deposit"]["id"]
    re_assign = client.post(
        f"/api/v1/deposits/{dep2_id}/assign",
        headers=env["headers"],
        json={"payment_id": pay["id"]},
    )
    assert re_assign.status_code == 409

    # Reject dep2 -> status=rejected, cannot be assigned afterward
    rejected = client.post(f"/api/v1/deposits/{dep2_id}/reject", headers=env["headers"])
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"

    pay2 = client.post(
        "/api/v1/payments",
        headers={"X-API-Key": env["api_key"]},
        json={"amount": 100_000, "order_ref": "MANUAL-2"},
    ).json()
    assert (
        client.post(
            f"/api/v1/deposits/{dep2_id}/assign",
            headers=env["headers"],
            json={"payment_id": pay2["id"]},
        ).status_code
        == 409
    )


def test_ambiguous_multi_candidate_never_auto_confirms(client: TestClient, db_session: Session):
    """FR-16: If 2 candidate payments match the same deposit, confirm NEITHER."""
    env = _bootstrap_seller_environment(client, "09126666669")
    t_now = datetime(2026, 12, 31, 10, 0, 0, tzinfo=UTC)

    # Simulate two overlapping payments with identical unique_amount on the same card
    p1 = Payment(
        store_id=env["store"]["id"],
        card_id=env["card1"]["id"],
        order_ref="AMB-1",
        base_amount=700_000,
        unique_amount=700_123,
        status=PaymentStatus.PENDING.value,
        created_at=t_now,
        expires_at=t_now + timedelta(minutes=30),
    )
    p2 = Payment(
        store_id=env["store"]["id"],
        card_id=env["card1"]["id"],
        order_ref="AMB-2",
        base_amount=700_000,
        unique_amount=700_123,
        status=PaymentStatus.PENDING.value,
        created_at=t_now,
        expires_at=t_now + timedelta(minutes=30),
    )
    db_session.add_all([p1, p2])
    db_session.commit()

    seller = db_session.get(
        __import__("app.models", fromlist=["Seller"]).Seller, env["seller"]["id"]
    )
    result = ingest_sms_and_match(
        db_session,
        seller=seller,
        raw_text="بانک ملی\nواریز: 7,001,230 ریال\nبه کارت: ****4455",
        received_at=t_now + timedelta(minutes=5),
    )
    assert result.matched_payment is None
    assert result.candidate_count == 2
    assert result.deposit.status == "unmatched"
    db_session.refresh(p1)
    db_session.refresh(p2)
    assert p1.status == PaymentStatus.PENDING.value
    assert p2.status == PaymentStatus.PENDING.value


def test_ignored_sms_and_revoked_device_token(client: TestClient):
    env = _bootstrap_seller_environment(client, "09126666670")

    otp_resp = client.post(
        "/api/v1/sms/ingest",
        headers={"X-Device-Token": env["device_token"]},
        json={"raw_text": "بانک ملی\nرمز پویا: 448822\nمبلغ: 5,001,370 ریال"},
    )
    assert otp_resp.status_code == 200
    assert otp_resp.json()["deposit"]["status"] == "ignored"
    assert otp_resp.json()["ignore_reason"] == "otp"

    # Unmatched queue must stay empty!
    assert client.get("/api/v1/deposits?status=unmatched", headers=env["headers"]).json() == []

    # Revoke device token -> 401 on ingest
    client.post(f"/api/v1/device-tokens/{env['device_token_id']}/revoke", headers=env["headers"])
    revoked_resp = client.post(
        "/api/v1/sms/ingest",
        headers={"X-Device-Token": env["device_token"]},
        json={"raw_text": "بانک ملی\nواریز: 5,001,370 ریال\nبه کارت: ****4455"},
    )
    assert revoked_resp.status_code == 401


def test_real_blubank_sms_without_last4_matches_unique_saman_card_only(
    client: TestClient, db_session: Session
):
    """Real BluBank SMS omits last4; auto-match when seller has 1 Melli + 1 Saman/Blu card,
    but stay unmatched when seller has 2 Saman/Blu cards."""
    env = _bootstrap_seller_environment(client, "09126666671", add_second_card=False)
    # Add a BluBank (62198618...) card alongside the Melli card
    blu_card = client.post(
        "/api/v1/cards",
        headers=env["headers"],
        json={"card_number": "6219861800000001", "holder_name": "فروشنده بلو"},
    )
    assert blu_card.status_code == 201, blu_card.text
    blu_card_data = blu_card.json()
    assert blu_card_data["bank"] == "بلوبانک (سامان)"

    blu_store = client.post(
        "/api/v1/stores",
        headers=env["headers"],
        json={"name": "فروشگاه بلو", "card_id": blu_card_data["id"], "expiry_minutes": 30},
    ).json()

    t_created = datetime(2026, 12, 31, 12, 33, 12, tzinfo=UTC)  # 16:03:12 Tehran
    store_obj = db_session.get(
        __import__("app.models", fromlist=["Store"]).Store, blu_store["id"]
    )
    payment = create_or_get_payment(
        db_session, store=store_obj, base_amount=10_000, order_ref="REAL-BLU-01", now=t_created
    ).payment

    real_blu_sms = (
        "بلو\n"
        "واریز پول\n"
        f"کاربر عزیز، {payment.unique_amount * 10:,}ریال به حساب شما نشست.\n"
        "موجودی: 5,000,000 ریال\n"
        "۱۶:۰۵\n"
        "۱۴۰۵.۱۰.۱۰"
    )
    resp = client.post(
        "/api/v1/sms/ingest",
        headers={"X-Device-Token": env["device_token"]},
        json={
            "raw_text": real_blu_sms,
            "received_at": datetime(2026, 12, 31, 12, 35, 30, tzinfo=UTC).isoformat(),
        },
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["matched_payment_id"] == payment.id
    assert body["deposit"]["status"] == "matched"
    assert body["deposit"]["card_id"] == blu_card_data["id"]

    # Adding a SECOND Saman/Blu card makes missing-last4 ambiguous -> MUST go to manual review
    second_saman = client.post(
        "/api/v1/cards",
        headers=env["headers"],
        json={"card_number": "6219861900000000", "holder_name": "کارت دوم سامان"},
    )
    assert second_saman.status_code == 201, second_saman.text

    payment2 = create_or_get_payment(
        db_session, store=store_obj, base_amount=10_000, order_ref="REAL-BLU-02", now=t_created
    ).payment
    real_blu_sms_2 = (
        "بلو\n"
        "واریز پول\n"
        f"کاربر عزیز، {payment2.unique_amount * 10:,}ریال به حساب شما نشست.\n"
        "موجودی: 5,100,000 ریال\n"
        "۱۶:۰۶\n"
        "۱۴۰۵.۱۰.۱۰"
    )
    resp2 = client.post(
        "/api/v1/sms/ingest",
        headers={"X-Device-Token": env["device_token"]},
        json={
            "raw_text": real_blu_sms_2,
            "received_at": datetime(2026, 12, 31, 12, 36, 30, tzinfo=UTC).isoformat(),
        },
    )
    assert resp2.status_code == 200, resp2.text
    assert resp2.json()["matched_payment_id"] is None
    assert resp2.json()["deposit"]["status"] == "unmatched"
