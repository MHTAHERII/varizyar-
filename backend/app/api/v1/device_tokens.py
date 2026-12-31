from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_seller
from app.core.security import generate_device_token, utc_now
from app.db.session import get_db
from app.models import DeviceToken, Seller
from app.schemas.device_token import (
    DeviceTokenCreatedResponse,
    DeviceTokenCreateRequest,
    DeviceTokenResponse,
)

router = APIRouter(prefix="/device-tokens", tags=["Device Tokens"])


def _to_device_token_response(token: DeviceToken) -> DeviceTokenResponse:
    return DeviceTokenResponse(
        id=token.id,
        name=token.name,
        token_prefix=token.token_prefix,
        is_active=token.revoked_at is None,
        revoked_at=token.revoked_at,
        created_at=token.created_at,
    )


@router.post("", response_model=DeviceTokenCreatedResponse, status_code=status.HTTP_201_CREATED)
def create_device_token(
    payload: DeviceTokenCreateRequest,
    current_seller: Seller = Depends(get_current_seller),
    db: Session = Depends(get_db),
) -> DeviceTokenCreatedResponse:
    raw_token, token_hash, token_prefix = generate_device_token()
    device_token = DeviceToken(
        seller_id=current_seller.id,
        name=payload.name,
        token_hash=token_hash,
        token_prefix=token_prefix,
    )
    db.add(device_token)
    db.commit()
    db.refresh(device_token)

    return DeviceTokenCreatedResponse(
        id=device_token.id,
        name=device_token.name,
        token_prefix=device_token.token_prefix,
        is_active=True,
        revoked_at=None,
        created_at=device_token.created_at,
        token=raw_token,
    )


@router.get("", response_model=list[DeviceTokenResponse])
def list_device_tokens(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_seller: Seller = Depends(get_current_seller),
    db: Session = Depends(get_db),
) -> list[DeviceTokenResponse]:
    tokens = db.scalars(
        select(DeviceToken)
        .where(DeviceToken.seller_id == current_seller.id)
        .order_by(DeviceToken.created_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return [_to_device_token_response(token) for token in tokens]


@router.post("/{token_id}/revoke", response_model=DeviceTokenResponse)
def revoke_device_token(
    token_id: str,
    current_seller: Seller = Depends(get_current_seller),
    db: Session = Depends(get_db),
) -> DeviceTokenResponse:
    device_token = db.scalar(
        select(DeviceToken).where(
            DeviceToken.id == token_id,
            DeviceToken.seller_id == current_seller.id,
        )
    )
    if device_token is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="توکن دستگاه یافت نشد",
        )

    if device_token.revoked_at is None:
        device_token.revoked_at = utc_now()
        db.commit()
        db.refresh(device_token)

    return _to_device_token_response(device_token)
