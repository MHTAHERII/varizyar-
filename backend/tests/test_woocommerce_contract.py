import json
from datetime import UTC, datetime
from pathlib import Path

from app.core.security import sign_webhook_payload
from app.models import Payment
from app.services.webhook_service import build_webhook_payload

PLUGIN_ROOT = Path(__file__).resolve().parents[2] / "woocommerce-plugin" / "varizyar-woocommerce"


def test_woocommerce_plugin_files_exist_and_keep_secrets_off_browser():
    """Verify FR-28 security invariant and expected plugin layout."""
    required = [
        "varizyar-woocommerce.php",
        "includes/class-varizyar-currency.php",
        "includes/class-varizyar-signature.php",
        "includes/class-varizyar-api-client.php",
        "includes/class-varizyar-webhook-processor.php",
        "includes/class-varizyar-gateway.php",
        "includes/class-varizyar-blocks.php",
        "assets/css/varizyar-checkout.css",
        "assets/js/varizyar-payment.js",
        "assets/js/varizyar-blocks.js",
        "tests/run_tests.php",
    ]
    for rel in required:
        assert (PLUGIN_ROOT / rel).is_file(), f"Missing plugin file: {rel}"

    # FR-28: Browser scripts must NEVER reference api_key or webhook_secret
    for js_rel in ("assets/js/varizyar-payment.js", "assets/js/varizyar-blocks.js"):
        content = (PLUGIN_ROOT / js_rel).read_text(encoding="utf-8").lower()
        assert "api_key" not in content
        assert "x-api-key" not in content
        assert "webhook_secret" not in content


def test_backend_webhook_payload_matches_woocommerce_plugin_contract():
    """Verify exact payload keys & HMAC header contract expected by PHP processor."""
    payment = Payment(
        id="pay-wc-1001",
        store_id="store-1",
        card_id="card-1",
        order_ref="1001",
        base_amount=500_000,
        unique_amount=500_137,
        status="confirmed",
        created_at=datetime(2026, 12, 31, 10, 0, 0, tzinfo=UTC),
        expires_at=datetime(2026, 12, 31, 10, 30, 0, tzinfo=UTC),
        confirmed_at=datetime(2026, 12, 31, 10, 5, 0, tzinfo=UTC),
    )
    raw = build_webhook_payload(payment)
    data = json.loads(raw.decode("utf-8"))

    # Keys checked by VarizYar_Webhook_Processor::process()
    assert data["event"] == "payment.confirmed"
    assert data["payment_id"] == "pay-wc-1001"
    assert data["order_ref"] == "1001"
    assert data["amount"] == 500_137
    assert data["confirmed_at"] == "2026-12-31T10:05:00+00:00"

    sig = sign_webhook_payload(raw, "whsec_contract_test")
    assert len(sig) == 64
    assert all(ch in "0123456789abcdef" for ch in sig)

    # Verify PHP gateway listens on HTTP_X_VARIZYAR_SIGNATURE, nonces, HPOS & SSL verify
    gateway_php = (PLUGIN_ROOT / "includes/class-varizyar-gateway.php").read_text(encoding="utf-8")
    assert "HTTP_X_VARIZYAR_SIGNATURE" in gateway_php
    assert "HTTP_X_VARIZYAR_TIMESTAMP" in gateway_php
    assert "woocommerce_api_varizyar" in gateway_php
    assert "woocommerce_api_varizyar_status" in gateway_php
    assert "wp_verify_nonce" in gateway_php
    assert "wp_nonce_url" in gateway_php
    assert "can_view_order_payment" in gateway_php
    assert "_varizyar_known_payments" in gateway_php
    assert "get_post_meta(" not in gateway_php
    assert "update_post_meta(" not in gateway_php

    processor_php = (
        PLUGIN_ROOT / "includes/class-varizyar-webhook-processor.php"
    ).read_text(encoding="utf-8")
    assert "_varizyar_known_payments" in processor_php

    api_client_php = (PLUGIN_ROOT / "includes/class-varizyar-api-client.php").read_text(
        encoding="utf-8"
    )
    assert "'sslverify' => true" in api_client_php

    assert (PLUGIN_ROOT / "uninstall.php").is_file()
    assert (PLUGIN_ROOT / "index.php").is_file()
    assert (PLUGIN_ROOT / "includes/index.php").is_file()
