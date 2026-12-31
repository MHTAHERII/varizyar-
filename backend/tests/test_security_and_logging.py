import logging

from app.core.logging import SensitiveDataFilter, redact_sensitive_text
from app.core.security import (
    decrypt_secret,
    encrypt_secret,
    generate_api_key,
    generate_device_token,
    hash_password,
    sign_webhook_payload,
    verify_password,
    verify_token_hash,
    verify_webhook_signature,
)


def test_password_hashing_and_verification():
    hashed = hash_password("MySecurePass!2026")
    assert hashed != "MySecurePass!2026"
    assert verify_password("MySecurePass!2026", hashed) is True
    assert verify_password("WrongPass", hashed) is False


def test_encryption_roundtrip():
    card_num = "6037991122334455"
    encrypted = encrypt_secret(card_num)
    assert card_num not in encrypted
    assert decrypt_secret(encrypted) == card_num


def test_token_generation_and_hash_verification():
    raw_key, key_hash, prefix = generate_api_key()
    assert raw_key.startswith("vy_live_")
    assert prefix.startswith("vy_live_")
    assert raw_key != key_hash
    assert verify_token_hash(raw_key, key_hash) is True
    assert verify_token_hash("vy_live_wrong", key_hash) is False

    raw_dev, dev_hash, dev_prefix = generate_device_token()
    assert raw_dev.startswith("vy_dev_")
    assert dev_prefix.startswith("vy_dev_")
    assert verify_token_hash(raw_dev, dev_hash) is True


def test_webhook_hmac_sign_and_fail_closed_verify():
    payload = b'{"payment_id":"p1","order_ref":"1001","amount":500137}'
    secret = "whsec_super_secret_key_12345"
    sig = sign_webhook_payload(payload, secret)

    assert verify_webhook_signature(payload, secret, sig) is True
    assert verify_webhook_signature(payload, secret, "invalid_sig") is False
    assert verify_webhook_signature(payload, "", sig) is False
    assert verify_webhook_signature(payload, secret, "") is False


def test_log_redaction_masks_card_and_secrets():
    raw_msg = (
        "Card 6037-9911-2233-4455 and Persian ۶۱۰۴۳۳۷۷۸۸۹۹۱۱۲۱ "
        "with key vy_live_abcdefgh12345678 and Bearer eyJhbGciOiJIUzI1NiJ9.abc.def"
    )
    redacted = redact_sensitive_text(raw_msg)
    assert "6037" not in redacted
    assert "****-****-****-4455" in redacted
    assert "****-****-****-1121" in redacted
    assert "vy_live_***REDACTED***" in redacted
    assert "eyJhbGci" not in redacted

    record = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Processing card %s with token %s",
        args=("6037991122334455", "vy_dev_secretvalue999999"),
        exc_info=None,
    )
    SensitiveDataFilter().filter(record)
    formatted = record.getMessage()
    assert "6037991122334455" not in formatted
    assert "****-****-****-4455" in formatted
    assert "vy_dev_***REDACTED***" in formatted
