from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_seller
from app.core.security import decrypt_secret, encrypt_secret
from app.core.validators import detect_bank_from_card, mask_card_number
from app.db.session import get_db
from app.models import Card, Payment, Seller, Store
from app.schemas.card import (
    CardCreateRequest,
    CardDetailResponse,
    CardSummaryResponse,
    CardUpdateRequest,
)

router = APIRouter(prefix="/cards", tags=["Cards"])


def _to_card_summary(card: Card) -> CardSummaryResponse:
    return CardSummaryResponse(
        id=card.id,
        holder_name=card.holder_name,
        bank=card.bank,
        last4=card.last4,
        account_last4=card.account_last4,
        masked_card_number=f"****-****-****-{card.last4}",
        created_at=card.created_at,
    )


def _to_card_detail(card: Card) -> CardDetailResponse:
    raw_number = decrypt_secret(card.card_number_encrypted)
    return CardDetailResponse(
        id=card.id,
        holder_name=card.holder_name,
        bank=card.bank,
        last4=card.last4,
        account_last4=card.account_last4,
        masked_card_number=mask_card_number(raw_number),
        card_number=raw_number,
        created_at=card.created_at,
    )


def _get_owned_card(db: Session, seller_id: str, card_id: str) -> Card:
    card = db.scalar(select(Card).where(Card.id == card_id, Card.seller_id == seller_id))
    if card is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="کارت مورد نظر یافت نشد",
        )
    return card


@router.post("", response_model=CardDetailResponse, status_code=status.HTTP_201_CREATED)
def create_card(
    payload: CardCreateRequest,
    current_seller: Seller = Depends(get_current_seller),
    db: Session = Depends(get_db),
) -> CardDetailResponse:
    bank_name = payload.bank or detect_bank_from_card(payload.card_number)
    if not bank_name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="نام بانک قابل تشخیص نبود؛ لطفاً نام بانک را وارد کنید",
        )

    card = Card(
        seller_id=current_seller.id,
        card_number_encrypted=encrypt_secret(payload.card_number),
        holder_name=payload.holder_name,
        bank=bank_name,
        last4=payload.card_number[-4:],
        account_last4=payload.account_last4,
    )
    db.add(card)
    db.commit()
    db.refresh(card)
    return _to_card_detail(card)


@router.get("", response_model=list[CardSummaryResponse])
def list_cards(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_seller: Seller = Depends(get_current_seller),
    db: Session = Depends(get_db),
) -> list[CardSummaryResponse]:
    cards = db.scalars(
        select(Card)
        .where(Card.seller_id == current_seller.id)
        .order_by(Card.created_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return [_to_card_summary(card) for card in cards]


@router.get("/{card_id}", response_model=CardDetailResponse)
def get_card(
    card_id: str,
    current_seller: Seller = Depends(get_current_seller),
    db: Session = Depends(get_db),
) -> CardDetailResponse:
    card = _get_owned_card(db, current_seller.id, card_id)
    return _to_card_detail(card)


@router.patch("/{card_id}", response_model=CardDetailResponse)
def update_card(
    card_id: str,
    payload: CardUpdateRequest,
    current_seller: Seller = Depends(get_current_seller),
    db: Session = Depends(get_db),
) -> CardDetailResponse:
    card = _get_owned_card(db, current_seller.id, card_id)
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(card, field, value)
    db.commit()
    db.refresh(card)
    return _to_card_detail(card)


@router.delete("/{card_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_card(
    card_id: str,
    current_seller: Seller = Depends(get_current_seller),
    db: Session = Depends(get_db),
) -> Response:
    card = _get_owned_card(db, current_seller.id, card_id)

    has_stores = db.scalar(select(Store.id).where(Store.card_id == card.id).limit(1))
    if has_stores is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="این کارت به یک یا چند فروشگاه متصل است و قابل حذف نیست",
        )

    has_payments = db.scalar(select(Payment.id).where(Payment.card_id == card.id).limit(1))
    if has_payments is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="برای این کارت سابقه پرداخت ثبت شده و قابل حذف نیست",
        )

    db.delete(card)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
