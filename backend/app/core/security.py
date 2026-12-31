import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

import bcrypt
import jwt
from cryptography.fernet import Fernet

from app.core.config import get_settings


def utc_now() -> datetime:
    return datetime.now(UTC)


def ensure_utc(dt: datetime) -> datetime:
    """Normalize naive (e.g. SQLite) or aware datetimes to timezone-aware UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def hash_password(password: str) -> str:
    """Hash a password with bcrypt."""
    encoded = password.encode("utf-8")
    if len(encoded) > 72:
        raise ValueError("رمز عبور نباید بیش از ۷۲ بایت باشد")
    return bcrypt.hashpw(encoded, bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against its bcrypt hash."""
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(subject: str, extra_claims: dict[str, Any] | None = None) -> str:
    """Create a stateless JWT access token for a seller."""
    settings = get_settings()
    now = utc_now()
    payload: dict[str, Any] = {
        "sub": subject,
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_expire_minutes),
    }
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT access token."""
    settings = get_settings()
    payload = jwt.decode(
        token,
        settings.jwt_secret_key,
        algorithms=[settings.jwt_algorithm],
    )
    if payload.get("type") != "access" or not payload.get("sub"):
        raise jwt.InvalidTokenError("Invalid token claims")
    return payload


def _get_fernet() -> Fernet:
    return Fernet(get_settings().encryption_key.encode("utf-8"))


def encrypt_secret(plaintext: str) -> str:
    """Encrypt sensitive fields at rest (card_number, webhook_secret) per NFR-02."""
    return _get_fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_secret(ciphertext: str) -> str:
    """Decrypt a Fernet-encrypted sensitive field."""
    return _get_fernet().decrypt(ciphertext.encode("utf-8")).decode("utf-8")


def hash_token(raw_token: str) -> str:
    """Compute a keyed SHA-256 hash for API keys and device tokens."""
    pepper = get_settings().token_hash_pepper.encode("utf-8")
    return hmac.new(pepper, raw_token.encode("utf-8"), hashlib.sha256).hexdigest()


def verify_token_hash(raw_token: str, stored_hash: str) -> bool:
    """Constant-time verification of a raw token against its stored hash."""
    if not raw_token or not stored_hash:
        return False
    computed = hash_token(raw_token)
    return hmac.compare_digest(computed, stored_hash)


def generate_api_key() -> tuple[str, str, str]:
    """Return (raw_key, key_hash, display_prefix) for a store API key."""
    raw = f"vy_live_{secrets.token_urlsafe(32)}"
    return raw, hash_token(raw), f"{raw[:12]}..."


def generate_webhook_secret() -> str:
    """Generate a high-entropy webhook signing secret."""
    return f"whsec_{secrets.token_urlsafe(32)}"


def generate_device_token() -> tuple[str, str, str]:
    """Return (raw_token, token_hash, display_prefix) for an SMS ingest device token."""
    raw = f"vy_dev_{secrets.token_urlsafe(32)}"
    return raw, hash_token(raw), f"{raw[:11]}..."


def sign_webhook_payload(payload_bytes: bytes, webhook_secret: str) -> str:
    """Compute hex-encoded HMAC-SHA256 signature for webhook body (FR-19)."""
    if not webhook_secret:
        raise ValueError("Webhook secret must not be empty")
    return hmac.new(
        webhook_secret.encode("utf-8"),
        payload_bytes,
        hashlib.sha256,
    ).hexdigest()


def verify_webhook_signature(payload_bytes: bytes, webhook_secret: str, signature: str) -> bool:
    """Fail-closed constant-time verification of HMAC-SHA256 webhook signature."""
    if not webhook_secret or not signature:
        return False
    expected = sign_webhook_payload(payload_bytes, webhook_secret)
    return hmac.compare_digest(expected, signature.strip().lower())
