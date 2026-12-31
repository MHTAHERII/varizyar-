from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_seller
from app.core.security import (
    decrypt_secret,
    encrypt_secret,
    generate_api_key,
    generate_webhook_secret,
)
from app.db.session import get_db
from app.models import Card, Payment, Seller, Store
from app.schemas.store import (
    ApiKeyRegeneratedResponse,
    StoreCreatedResponse,
    StoreCreateRequest,
    StoreResponse,
    StoreUpdateRequest,
    WebhookSecretRegeneratedResponse,
)

router = APIRouter(prefix="/stores", tags=["Stores"])


def _mask_webhook_secret(secret: str) -> str:
    if len(secret) <= 10:
        return "whsec_***"
    return f"{secret[:10]}...{secret[-4:]}"


def _to_store_response(store: Store) -> StoreResponse:
    raw_secret = decrypt_secret(store.webhook_secret_encrypted)
    return StoreResponse(
        id=store.id,
        card_id=store.card_id,
        name=store.name,
        api_key_prefix=store.api_key_prefix,
        webhook_url=store.webhook_url,
        webhook_secret_masked=_mask_webhook_secret(raw_secret),
        expiry_minutes=store.expiry_minutes,
        created_at=store.created_at,
    )


def _get_owned_store(db: Session, seller_id: str, store_id: str) -> Store:
    store = db.scalar(select(Store).where(Store.id == store_id, Store.seller_id == seller_id))
    if store is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="فروشگاه مورد نظر یافت نشد",
        )
    return store


def _verify_owned_card(db: Session, seller_id: str, card_id: str) -> Card:
    card = db.scalar(select(Card).where(Card.id == card_id, Card.seller_id == seller_id))
    if card is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="کارت مقصد متعلق به شما نیست یا وجود ندارد",
        )
    return card


@router.post("", response_model=StoreCreatedResponse, status_code=status.HTTP_201_CREATED)
def create_store(
    payload: StoreCreateRequest,
    current_seller: Seller = Depends(get_current_seller),
    db: Session = Depends(get_db),
) -> StoreCreatedResponse:
    _verify_owned_card(db, current_seller.id, payload.card_id)

    raw_api_key, api_key_hash, api_key_prefix = generate_api_key()
    raw_webhook_secret = generate_webhook_secret()

    store = Store(
        seller_id=current_seller.id,
        card_id=payload.card_id,
        name=payload.name,
        api_key_hash=api_key_hash,
        api_key_prefix=api_key_prefix,
        webhook_url=payload.webhook_url,
        webhook_secret_encrypted=encrypt_secret(raw_webhook_secret),
        expiry_minutes=payload.expiry_minutes,
    )
    db.add(store)
    db.commit()
    db.refresh(store)

    return StoreCreatedResponse(
        id=store.id,
        card_id=store.card_id,
        name=store.name,
        api_key_prefix=store.api_key_prefix,
        webhook_url=store.webhook_url,
        webhook_secret_masked=_mask_webhook_secret(raw_webhook_secret),
        expiry_minutes=store.expiry_minutes,
        created_at=store.created_at,
        api_key=raw_api_key,
        webhook_secret=raw_webhook_secret,
    )


@router.get("", response_model=list[StoreResponse])
def list_stores(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_seller: Seller = Depends(get_current_seller),
    db: Session = Depends(get_db),
) -> list[StoreResponse]:
    stores = db.scalars(
        select(Store)
        .where(Store.seller_id == current_seller.id)
        .order_by(Store.created_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return [_to_store_response(store) for store in stores]


@router.get("/{store_id}", response_model=StoreResponse)
def get_store(
    store_id: str,
    current_seller: Seller = Depends(get_current_seller),
    db: Session = Depends(get_db),
) -> StoreResponse:
    store = _get_owned_store(db, current_seller.id, store_id)
    return _to_store_response(store)


@router.patch("/{store_id}", response_model=StoreResponse)
def update_store(
    store_id: str,
    payload: StoreUpdateRequest,
    current_seller: Seller = Depends(get_current_seller),
    db: Session = Depends(get_db),
) -> StoreResponse:
    store = _get_owned_store(db, current_seller.id, store_id)
    updates = payload.model_dump(exclude_unset=True)

    if "card_id" in updates and updates["card_id"] is not None:
        _verify_owned_card(db, current_seller.id, updates["card_id"])

    if "webhook_url" in updates and updates["webhook_url"] == "":
        updates["webhook_url"] = None

    for field, value in updates.items():
        if value is not None or field == "webhook_url":
            setattr(store, field, value)

    db.commit()
    db.refresh(store)
    return _to_store_response(store)


@router.post("/{store_id}/regenerate-api-key", response_model=ApiKeyRegeneratedResponse)
def regenerate_api_key(
    store_id: str,
    current_seller: Seller = Depends(get_current_seller),
    db: Session = Depends(get_db),
) -> ApiKeyRegeneratedResponse:
    store = _get_owned_store(db, current_seller.id, store_id)
    raw_api_key, api_key_hash, api_key_prefix = generate_api_key()
    store.api_key_hash = api_key_hash
    store.api_key_prefix = api_key_prefix
    db.commit()
    return ApiKeyRegeneratedResponse(
        store_id=store.id,
        api_key=raw_api_key,
        api_key_prefix=api_key_prefix,
    )


@router.post(
    "/{store_id}/regenerate-webhook-secret",
    response_model=WebhookSecretRegeneratedResponse,
)
def regenerate_webhook_secret(
    store_id: str,
    current_seller: Seller = Depends(get_current_seller),
    db: Session = Depends(get_db),
) -> WebhookSecretRegeneratedResponse:
    store = _get_owned_store(db, current_seller.id, store_id)
    raw_secret = generate_webhook_secret()
    store.webhook_secret_encrypted = encrypt_secret(raw_secret)
    db.commit()
    return WebhookSecretRegeneratedResponse(
        store_id=store.id,
        webhook_secret=raw_secret,
        webhook_secret_masked=_mask_webhook_secret(raw_secret),
    )


@router.delete("/{store_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_store(
    store_id: str,
    current_seller: Seller = Depends(get_current_seller),
    db: Session = Depends(get_db),
) -> Response:
    """Delete a store owned by the seller when it has no payment history."""
    store = _get_owned_store(db, current_seller.id, store_id)

    has_payments = db.scalar(select(Payment.id).where(Payment.store_id == store.id).limit(1))
    if has_payments is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="برای این فروشگاه سابقه پرداخت ثبت شده و قابل حذف نیست",
        )

    db.delete(store)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
