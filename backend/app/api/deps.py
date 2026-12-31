import jwt
from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decode_access_token, hash_token, verify_token_hash
from app.db.session import get_db
from app.models import DeviceToken, Seller, Store
from app.services.webhook_service import HttpPostCallable, _default_http_post

_bearer_scheme = HTTPBearer(auto_error=False)


def get_current_seller(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
) -> Seller:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="احراز هویت الزامی است",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="توکن معتبر نیست یا منقضی شده است",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    seller = db.get(Seller, payload["sub"])
    if seller is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="حساب کاربری یافت نشد",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return seller


def get_store_by_api_key(
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    db: Session = Depends(get_db),
) -> Store:
    if not x_api_key or not x_api_key.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="کلید API فروشگاه ارسال نشده است",
        )

    raw_key = x_api_key.strip()
    key_hash = hash_token(raw_key)
    store = db.scalar(select(Store).where(Store.api_key_hash == key_hash))
    if store is None or not verify_token_hash(raw_key, store.api_key_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="کلید API نامعتبر است",
        )
    return store


def get_seller_by_device_token(
    x_device_token: str | None = Header(default=None, alias="X-Device-Token"),
    db: Session = Depends(get_db),
) -> Seller:
    if not x_device_token or not x_device_token.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="توکن دستگاه ارسال نشده است",
        )

    raw_token = x_device_token.strip()
    token_hash = hash_token(raw_token)
    device_token = db.scalar(
        select(DeviceToken).where(
            DeviceToken.token_hash == token_hash,
            DeviceToken.revoked_at.is_(None),
        )
    )
    if device_token is None or not verify_token_hash(raw_token, device_token.token_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="توکن دستگاه نامعتبر یا ابطال شده است",
        )

    seller = db.get(Seller, device_token.seller_id)
    if seller is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="فروشنده مرتبط با توکن یافت نشد",
        )
    return seller


def get_demo_seller(current_seller: Seller = Depends(get_current_seller)) -> Seller:
    """Restrict simulator endpoints strictly to demo accounts (FR-31)."""
    if not current_seller.is_demo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="شبیه‌ساز بانک فقط برای حساب دمو فعال است",
        )
    return current_seller


def get_webhook_http_post() -> HttpPostCallable:
    """Injectable HTTP sender for webhooks (overridable in tests)."""
    return _default_http_post
