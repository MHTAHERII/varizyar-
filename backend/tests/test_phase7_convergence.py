"""Phase 7 Convergence tests: SSRF, headers, rate limit, token regenerate, FR-34, health."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.validators import validate_webhook_url
from app.db.session import get_db
from app.main import create_app
from app.services.sms_parser import PARSER_VERSION


def _register_and_headers(client: TestClient, mobile: str) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={"mobile": mobile, "password": "StrongPassword123!"},
    )
    assert resp.status_code == 201
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


# ---------------------------------------------------------------------------
# T020: SSRF Guard in Production Webhook URLs + Security Headers + Rate Limit
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "bad_url",
    [
        "https://127.0.0.1/?wc-api=varizyar",
        "https://localhost/?wc-api=varizyar",
        "https://169.254.169.254/latest/meta-data/",
        "https://10.0.0.5/webhook",
        "https://192.168.1.10/webhook",
        "https://[::1]/webhook",
        "https://shop.internal/webhook",
        "https://user:pass@shop.ir/webhook",
    ],
)
def test_production_webhook_url_blocks_ssrf_and_credentials(bad_url: str) -> None:
    with pytest.raises(ValueError):
        validate_webhook_url(bad_url, require_https=True)


def test_production_webhook_url_allows_public_https_and_dev_allows_local_http() -> None:
    assert validate_webhook_url("https://shop.ir/?wc-api=varizyar", require_https=True) == (
        "https://shop.ir/?wc-api=varizyar"
    )
    assert validate_webhook_url("http://127.0.0.1:8080/?wc-api=varizyar", require_https=False) == (
        "http://127.0.0.1:8080/?wc-api=varizyar"
    )


def test_health_exposes_parser_version_and_security_headers(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["parser_version"] == PARSER_VERSION
    assert resp.headers["x-content-type-options"] == "nosniff"
    assert resp.headers["x-frame-options"] == "DENY"
    assert resp.headers["referrer-policy"] == "strict-origin-when-cross-origin"


def test_rate_limiter_enforces_429_on_auth_burst(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AUTH_RATE_LIMIT_PER_MINUTE", "3")
    get_settings.cache_clear()
    try:
        limited_app = create_app(enable_retry_worker=False, enable_rate_limit=True)

        def _override_db():
            yield db_session

        limited_app.dependency_overrides[get_db] = _override_db
        with TestClient(limited_app) as c:
            for _ in range(3):
                r = c.post(
                    "/api/v1/auth/login",
                    json={"mobile": "09121112233", "password": "wrong"},
                )
                assert r.status_code == 401
            blocked = c.post(
                "/api/v1/auth/login",
                json={"mobile": "09121112233", "password": "wrong"},
            )
            assert blocked.status_code == 429
            assert int(blocked.headers["retry-after"]) >= 1
    finally:
        get_settings.cache_clear()


# ---------------------------------------------------------------------------
# T021: Atomic Device Token Regeneration (FR-24)
# ---------------------------------------------------------------------------
def test_device_token_regenerate_revokes_old_and_issues_working_replacement(
    client: TestClient,
) -> None:
    headers = _register_and_headers(client, "09127770001")
    created = client.post("/api/v1/device-tokens", json={"name": "گوشی اصلی"}, headers=headers)
    assert created.status_code == 201
    old_id = created.json()["id"]
    old_raw = created.json()["token"]

    regen = client.post(f"/api/v1/device-tokens/{old_id}/regenerate", headers=headers)
    assert regen.status_code == 200
    new_data = regen.json()
    assert new_data["id"] != old_id
    assert new_data["name"] == "گوشی اصلی"
    assert new_data["is_active"] is True
    assert new_data["token"] != old_raw

    # Old token is immediately rejected on /api/v1/sms/ingest
    r_old = client.post(
        "/api/v1/sms/ingest",
        headers={"X-Device-Token": old_raw},
        json={"raw_text": "واریز 100,000 ریال", "sender": "BMI"},
    )
    assert r_old.status_code == 401

    # Replacement token works cleanly
    r_new = client.post(
        "/api/v1/sms/ingest",
        headers={"X-Device-Token": new_data["token"]},
        json={"raw_text": "رمز پویا: 123456", "sender": "BMI"},
    )
    assert r_new.status_code == 200


# ---------------------------------------------------------------------------
# T022: Configurable FR-34 Bank Sender Shortcode Whitelist in Ingest
# ---------------------------------------------------------------------------
def test_sender_whitelist_ignores_untrusted_sender_when_enabled(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    headers = _register_and_headers(client, "09127770002")
    card = client.post(
        "/api/v1/cards",
        json={"card_number": "6037991122334455", "holder_name": "فروشنده تست"},
        headers=headers,
    ).json()
    store = client.post(
        "/api/v1/stores",
        json={"name": "فروشگاه تست", "card_id": card["id"]},
        headers=headers,
    ).json()
    dev = client.post("/api/v1/device-tokens", json={"name": "گوشی"}, headers=headers).json()

    payment = client.post(
        "/api/v1/payments",
        headers={"X-API-Key": store["api_key"]},
        json={"amount": 200_000, "order_ref": "WL-100"},
    ).json()
    amt_rial = payment["unique_amount"] * 10

    monkeypatch.setenv("ENFORCE_BANK_SENDER_WHITELIST", "true")
    get_settings.cache_clear()
    try:
        # Untrusted personal mobile sender must be ignored and NOT confirm the payment!
        spoofed = client.post(
            "/api/v1/sms/ingest",
            headers={"X-Device-Token": dev["token"]},
            json={
                "sender": "+989121234567",
                "raw_text": f"بانک ملی ایران\nواریز: {amt_rial:,} ریال\nبه کارت: 6037****4455",
            },
        )
        assert spoofed.status_code == 200
        spoof_data = spoofed.json()
        assert spoof_data["deposit"]["status"] == "ignored"
        assert spoof_data["ignore_reason"] == "untrusted_sender"
        assert spoof_data["matched_payment_id"] is None

        # Official bank shortcode 'BMI' succeeds and confirms the payment!
        legit_sms = (
            f"بانک ملی ایران\nواریز: {amt_rial:,} ریال\n"
            "به کارت: 6037****4455\nپیگیری: 998877"
        )
        legit = client.post(
            "/api/v1/sms/ingest",
            headers={"X-Device-Token": dev["token"]},
            json={
                "sender": "BMI",
                "raw_text": legit_sms,
            },
        )
        assert legit.status_code == 200
        assert legit.json()["matched_payment_id"] == payment["id"]
    finally:
        get_settings.cache_clear()
