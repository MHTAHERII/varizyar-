import json
from datetime import UTC, datetime

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_webhook_http_post
from app.core.security import verify_webhook_signature
from app.models import DeviceToken, Seller
from app.services.bank_simulator import SIMULATED_BANKS, SimulationScenario, generate_bank_sms
from app.services.sms_parser import parse_bank_sms
from tests.conftest import register_and_get_headers

VALID_MELLI_CARD = "6037991122334455"


@pytest.mark.parametrize("bank_code", list(SIMULATED_BANKS.keys()))
def test_all_simulated_bank_templates_roundtrip_through_parser(bank_code: str):
    now = datetime(2026, 12, 31, 10, 55, 10, tzinfo=UTC)
    generated = generate_bank_sms(
        bank_code=bank_code,
        amount_toman=500_137,
        last4="4455",
        account_last4="7890",
        sms_time=now,
    )
    parsed = parse_bank_sms(generated.raw_text, received_at=now, sender=generated.sender)
    assert parsed.is_deposit is True, (
        f"Simulator output failed parser for {bank_code}: {generated.raw_text}"
    )
    assert parsed.amount_toman == 500_137
    assert parsed.has_exact_toman is True
    assert parsed.last4 in ("4455", "7890")
    assert parsed.sms_time is not None


def test_simulator_is_blocked_for_non_demo_accounts(client: TestClient):
    """FR-31: Simulator is strictly active ONLY for demo accounts."""
    headers, _ = register_and_get_headers(client, "09128888801")

    assert client.get("/api/v1/simulator/banks", headers=headers).status_code == 403
    assert (
        client.post(
            "/api/v1/simulator/preview",
            headers=headers,
            json={"bank_code": "melli", "amount": 500_137},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/simulator/send",
            headers=headers,
            json={"bank_code": "melli", "amount": 500_137},
        ).status_code
        == 403
    )


def test_demo_simulator_end_to_end_real_ingest_webhook_and_error_scenario(
    client: TestClient, db_session: Session
):
    """Full SRS §5 demo scenario via real /api/v1/sms/ingest endpoint."""
    captured_webhooks: list[dict] = []

    def fake_post(
        url: str, content: bytes, headers: dict[str, str], timeout: float
    ) -> httpx.Response:
        captured_webhooks.append({"url": url, "content": content, "headers": headers})
        return httpx.Response(200, text="ok")

    client.app.dependency_overrides[get_webhook_http_post] = lambda: fake_post
    try:
        headers, seller_data = register_and_get_headers(client, "09128888802")
        seller = db_session.get(Seller, seller_data["id"])
        assert seller is not None
        seller.is_demo = True
        db_session.commit()

        card = client.post(
            "/api/v1/cards",
            headers=headers,
            json={
                "card_number": VALID_MELLI_CARD,
                "holder_name": "فروشنده دمو",
                "account_last4": "7890",
            },
        ).json()
        store = client.post(
            "/api/v1/stores",
            headers=headers,
            json={
                "name": "فروشگاه دمو",
                "card_id": card["id"],
                "webhook_url": "http://wordpress/wc-api/varizyar",
                "expiry_minutes": 30,
            },
        ).json()

        # 1. List banks & preview
        banks_resp = client.get("/api/v1/simulator/banks", headers=headers)
        assert banks_resp.status_code == 200
        assert len(banks_resp.json()) >= 8

        preview = client.post(
            "/api/v1/simulator/preview",
            headers=headers,
            json={"bank_code": "mellat", "amount": 500_137, "card_id": card["id"]},
        )
        assert preview.status_code == 200
        assert "بانک ملت" in preview.json()["raw_text"]

        # 2. Customer checks out -> unique payment created
        payment = client.post(
            "/api/v1/payments",
            headers={"X-API-Key": store["api_key"]},
            json={"amount": 500_000, "order_ref": "DEMO-ORDER-1"},
        ).json()

        # 3. Simulator sends matching deposit SMS to REAL /api/v1/sms/ingest
        sim_send = client.post(
            "/api/v1/simulator/send",
            headers=headers,
            json={
                "bank_code": "melli",
                "amount": payment["unique_amount"],
                "card_id": card["id"],
            },
        )
        assert sim_send.status_code == 200, sim_send.text
        sim_data = sim_send.json()
        assert sim_data["ingest_status_code"] == 200
        assert sim_data["ingest_result"]["matched_payment_id"] == payment["id"]
        assert sim_data["ingest_result"]["deposit"]["status"] == "matched"

        # 4. Signed webhook was delivered to store!
        assert len(captured_webhooks) == 1
        wh = captured_webhooks[0]
        assert verify_webhook_signature(
            wh["content"], store["webhook_secret"], wh["headers"]["X-VarizYar-Signature"]
        )
        wh_body = json.loads(wh["content"].decode("utf-8"))
        assert wh_body["order_ref"] == "DEMO-ORDER-1"
        assert wh_body["amount"] == payment["unique_amount"]

        # Ephemeral simulator device token was cleaned up (revoked) immediately after send
        active_tokens = db_session.scalars(
            select(DeviceToken).where(
                DeviceToken.seller_id == seller.id,
                DeviceToken.revoked_at.is_(None),
            )
        ).all()
        assert active_tokens == []

        # 5. SRS §5 Step 5 (Error scenario): wrong amount -> unmatched queue, NO confirmation
        payment2 = client.post(
            "/api/v1/payments",
            headers={"X-API-Key": store["api_key"]},
            json={"amount": 250_000, "order_ref": "DEMO-ORDER-2"},
        ).json()
        wrong_sim = client.post(
            "/api/v1/simulator/send",
            headers=headers,
            json={
                "bank_code": "saman",
                "amount": 250_000,  # missing unique suffix!
                "card_id": card["id"],
            },
        )
        assert wrong_sim.status_code == 200
        assert wrong_sim.json()["ingest_result"]["matched_payment_id"] is None
        assert wrong_sim.json()["ingest_result"]["deposit"]["status"] == "unmatched"
        assert len(captured_webhooks) == 1  # Still only 1 webhook!

        # Payment 2 stays pending
        p2_status = client.get(
            f"/api/v1/payments/{payment2['id']}",
            headers={"X-API-Key": store["api_key"]},
        ).json()
        assert p2_status["status"] == "pending"

        # 6. Simulator OTP scenario -> ignored
        otp_sim = client.post(
            "/api/v1/simulator/send",
            headers=headers,
            json={
                "bank_code": "melli",
                "amount": payment2["unique_amount"],
                "card_id": card["id"],
                "scenario": SimulationScenario.OTP.value,
            },
        )
        assert otp_sim.status_code == 200
        assert otp_sim.json()["ingest_result"]["deposit"]["status"] == "ignored"

        # 7. Explicit invalid device token fails with 401 from real /api/v1/sms/ingest
        bad_tok = client.post(
            "/api/v1/simulator/send",
            headers=headers,
            json={
                "bank_code": "melli",
                "amount": 100_000,
                "device_token": "vy_dev_invalid_token_12345",
            },
        )
        assert bad_tok.status_code == 401
    finally:
        client.app.dependency_overrides.pop(get_webhook_http_post, None)
