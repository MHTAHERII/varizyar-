import json
import time
from datetime import UTC, datetime, timedelta

import httpx
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.deps import get_webhook_http_post
from app.core.security import verify_webhook_signature
from app.models import Payment, PaymentStatus, WebhookDelivery, WebhookStatus
from app.services.webhook_service import (
    RETRY_DELAYS_MINUTES,
    deliver_webhook_attempt,
    process_due_webhook_retries,
)
from tests.conftest import register_and_get_headers

VALID_MELLI_CARD = "6037991122334455"


def _setup_webhook_store(
    client: TestClient,
    mobile: str,
    webhook_url: str = "http://shop.test/wc-api/varizyar",
) -> dict:
    headers, seller = register_and_get_headers(client, mobile)
    card = client.post(
        "/api/v1/cards",
        headers=headers,
        json={
            "card_number": VALID_MELLI_CARD,
            "holder_name": "رضا نوری",
            "account_last4": "7890",
        },
    ).json()
    store = client.post(
        "/api/v1/stores",
        headers=headers,
        json={
            "name": "فروشگاه وبهوک",
            "card_id": card["id"],
            "webhook_url": webhook_url,
            "expiry_minutes": 30,
        },
    ).json()
    dev = client.post(
        "/api/v1/device-tokens",
        headers=headers,
        json={"name": "گوشی تست"},
    ).json()
    return {
        "headers": headers,
        "seller": seller,
        "card": card,
        "store": store,
        "api_key": store["api_key"],
        "webhook_secret": store["webhook_secret"],
        "device_token": dev["token"],
    }


def test_sms_match_dispatches_signed_hmac_webhook_under_5_seconds(client: TestClient):
    captured: list[dict] = []

    def fake_post(
        url: str, content: bytes, headers: dict[str, str], timeout: float
    ) -> httpx.Response:
        captured.append({"url": url, "content": content, "headers": headers, "timeout": timeout})
        return httpx.Response(200, text="ok")

    client.app.dependency_overrides[get_webhook_http_post] = lambda: fake_post
    try:
        env = _setup_webhook_store(client, "09127777701")
        payment = client.post(
            "/api/v1/payments",
            headers={"X-API-Key": env["api_key"]},
            json={"amount": 500_000, "order_ref": "WC-5001"},
        ).json()

        sms = (
            f"بانک ملی ایران\nواریز: {payment['unique_amount'] * 10:,} ریال\nبه کارت: 6037****4455"
        )
        t_start = time.monotonic()
        resp = client.post(
            "/api/v1/sms/ingest",
            headers={"X-Device-Token": env["device_token"]},
            json={"raw_text": sms},
        )
        elapsed = time.monotonic() - t_start

        assert resp.status_code == 200
        assert resp.json()["matched_payment_id"] == payment["id"]
        assert elapsed < 5.0  # NFR-01: < 5 seconds

        assert len(captured) == 1
        req = captured[0]
        assert req["url"] == "http://shop.test/wc-api/varizyar"
        assert req["headers"]["X-VarizYar-Event"] == "payment.confirmed"

        # Verify HMAC-SHA256 signature (FR-19, NFR-02)
        sig = req["headers"]["X-VarizYar-Signature"]
        assert verify_webhook_signature(req["content"], env["webhook_secret"], sig) is True
        assert verify_webhook_signature(req["content"], "wrong_secret", sig) is False
        assert verify_webhook_signature(req["content"] + b" ", env["webhook_secret"], sig) is False

        body = json.loads(req["content"].decode("utf-8"))
        assert body["event"] == "payment.confirmed"
        assert body["payment_id"] == payment["id"]
        assert body["order_ref"] == "WC-5001"
        assert body["base_amount"] == 500_000
        assert body["amount"] == payment["unique_amount"]
        assert body["confirmed_at"]

        # Duplicate SMS must NOT resend webhook (NFR-04)
        dup = client.post(
            "/api/v1/sms/ingest",
            headers={"X-Device-Token": env["device_token"]},
            json={"raw_text": sms},
        )
        assert dup.json()["duplicate"] is True
        assert len(captured) == 1

        # Seller can inspect webhook delivery log
        logs = client.get(
            f"/api/v1/payments/{payment['id']}/webhooks",
            headers=env["headers"],
        )
        assert logs.status_code == 200
        log_items = logs.json()
        assert len(log_items) == 1
        assert log_items[0]["attempt"] == 1
        assert log_items[0]["status"] == "delivered"
        assert log_items[0]["response_code"] == 200
        assert log_items[0]["next_retry_at"] is None
    finally:
        client.app.dependency_overrides.pop(get_webhook_http_post, None)


def test_manual_assign_dispatches_signed_webhook(client: TestClient):
    captured: list[dict] = []

    def fake_post(
        url: str, content: bytes, headers: dict[str, str], timeout: float
    ) -> httpx.Response:
        captured.append({"url": url, "content": content, "headers": headers})
        return httpx.Response(200, text="accepted")

    client.app.dependency_overrides[get_webhook_http_post] = lambda: fake_post
    try:
        env = _setup_webhook_store(client, "09127777702")
        payment = client.post(
            "/api/v1/payments",
            headers={"X-API-Key": env["api_key"]},
            json={"amount": 300_000, "order_ref": "WC-5002"},
        ).json()

        # Wrong amount -> goes to manual review, NO webhook fired
        ing = client.post(
            "/api/v1/sms/ingest",
            headers={"X-Device-Token": env["device_token"]},
            json={"raw_text": "بانک ملی\nواریز: 3,000,000 ریال\nبه کارت: ****4455"},
        ).json()
        assert ing["deposit"]["status"] == "unmatched"
        assert len(captured) == 0

        # Manual assign confirms payment and dispatches signed webhook (FR-18)
        assigned = client.post(
            f"/api/v1/deposits/{ing['deposit']['id']}/assign",
            headers=env["headers"],
            json={"payment_id": payment["id"]},
        )
        assert assigned.status_code == 200
        assert len(captured) == 1
        sig = captured[0]["headers"]["X-VarizYar-Signature"]
        assert verify_webhook_signature(captured[0]["content"], env["webhook_secret"], sig) is True
    finally:
        client.app.dependency_overrides.pop(get_webhook_http_post, None)


def test_webhook_retry_schedule_exact_5_retries_and_stop(client: TestClient, db_session: Session):
    """FR-20: On failure, retry up to 5 times at 1, 5, 15, 30, 60 minutes (6 total attempts)."""
    env = _setup_webhook_store(client, "09127777703")
    pay_data = client.post(
        "/api/v1/payments",
        headers={"X-API-Key": env["api_key"]},
        json={"amount": 100_000, "order_ref": "WC-RETRY"},
    ).json()

    payment = db_session.get(Payment, pay_data["id"])
    assert payment is not None
    payment.status = PaymentStatus.CONFIRMED.value
    payment.confirmed_at = datetime(2026, 12, 31, 12, 0, 0, tzinfo=UTC)
    db_session.commit()

    def always_fail(
        url: str, content: bytes, headers: dict[str, str], timeout: float
    ) -> httpx.Response:
        return httpx.Response(503, text="Store temporarily down")

    t = datetime(2026, 12, 31, 12, 0, 0, tzinfo=UTC)
    first = deliver_webhook_attempt(
        db_session, payment=payment, attempt=1, now=t, http_post=always_fail
    )
    assert first is not None
    assert first.attempt == 1
    assert first.status == WebhookStatus.FAILED.value
    assert first.response_code == 503
    assert first.next_retry_at == t + timedelta(minutes=1)

    # Not yet due at +30 seconds
    early = process_due_webhook_retries(
        db_session, now=t + timedelta(seconds=30), http_post=always_fail
    )
    assert early == []

    # Step through all 5 retries verifying exact 1, 5, 15, 30, 60 min intervals
    expected_attempt = 2
    for idx, delay_min in enumerate(RETRY_DELAYS_MINUTES):
        t = t + timedelta(minutes=delay_min)
        retries = process_due_webhook_retries(db_session, now=t, http_post=always_fail)
        assert len(retries) == 1
        d = retries[0]
        assert d.attempt == expected_attempt
        assert d.status == WebhookStatus.FAILED.value

        if idx < len(RETRY_DELAYS_MINUTES) - 1:
            next_delay = RETRY_DELAYS_MINUTES[idx + 1]
            assert d.next_retry_at == t + timedelta(minutes=next_delay)
        else:
            # 6th attempt (5th retry) exhausted -> no further retries scheduled!
            assert d.next_retry_at is None
        expected_attempt += 1

    # No more retries even far in the future
    after_exhausted = process_due_webhook_retries(
        db_session, now=t + timedelta(hours=10), http_post=always_fail
    )
    assert after_exhausted == []

    all_deliveries = (
        db_session.query(WebhookDelivery).filter(WebhookDelivery.payment_id == payment.id).all()
    )
    assert len(all_deliveries) == 6


def test_webhook_recovers_after_network_exception_and_manual_retry(
    client: TestClient, db_session: Session
):
    """NFR-04: Temporary store outage does not lose confirmation; retry delivers cleanly."""
    env = _setup_webhook_store(client, "09127777704")
    other_headers, _ = register_and_get_headers(client, "09127777705")

    pay_data = client.post(
        "/api/v1/payments",
        headers={"X-API-Key": env["api_key"]},
        json={"amount": 200_000, "order_ref": "WC-RECOVER"},
    ).json()
    payment = db_session.get(Payment, pay_data["id"])
    assert payment is not None
    payment.status = PaymentStatus.CONFIRMED.value
    payment.confirmed_at = datetime(2026, 12, 31, 13, 0, 0, tzinfo=UTC)
    db_session.commit()

    def network_down(
        url: str, content: bytes, headers: dict[str, str], timeout: float
    ) -> httpx.Response:
        raise httpx.ConnectError("Connection refused")

    def store_online(
        url: str, content: bytes, headers: dict[str, str], timeout: float
    ) -> httpx.Response:
        return httpx.Response(200, text="recovered")

    d1 = deliver_webhook_attempt(
        db_session,
        payment=payment,
        attempt=1,
        now=payment.confirmed_at,
        http_post=network_down,
    )
    assert d1 is not None
    assert d1.status == WebhookStatus.FAILED.value
    assert d1.response_code is None
    assert "ConnectError" in (d1.error_message or "")

    # IDOR check: another seller cannot inspect or retry this payment's webhooks
    assert (
        client.get(f"/api/v1/payments/{payment.id}/webhooks", headers=other_headers).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/payments/{payment.id}/webhooks/retry", headers=other_headers
        ).status_code
        == 404
    )

    # Seller triggers manual retry once store is online
    client.app.dependency_overrides[get_webhook_http_post] = lambda: store_online
    try:
        retry_resp = client.post(
            f"/api/v1/payments/{payment.id}/webhooks/retry",
            headers=env["headers"],
        )
        assert retry_resp.status_code == 200
        assert retry_resp.json()["attempt"] == 2
        assert retry_resp.json()["status"] == "delivered"
        assert retry_resp.json()["response_code"] == 200
        assert retry_resp.json()["next_retry_at"] is None
    finally:
        client.app.dependency_overrides.pop(get_webhook_http_post, None)
