from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_seller
from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_db
from app.models import Seller
from app.schemas.auth import (
    AuthTokenResponse,
    SellerLoginRequest,
    SellerRegisterRequest,
    SellerResponse,
)

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register_seller(
    payload: SellerRegisterRequest,
    db: Session = Depends(get_db),
) -> AuthTokenResponse:
    existing = db.scalar(select(Seller).where(Seller.mobile == payload.mobile))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="این شماره موبایل قبلاً ثبت شده است",
        )

    seller = Seller(
        mobile=payload.mobile,
        password_hash=hash_password(payload.password),
    )
    db.add(seller)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="این شماره موبایل قبلاً ثبت شده است",
        ) from exc

    db.refresh(seller)
    token = create_access_token(seller.id)
    return AuthTokenResponse(
        access_token=token,
        seller=SellerResponse.model_validate(seller),
    )


@router.post("/login", response_model=AuthTokenResponse)
def login_seller(
    payload: SellerLoginRequest,
    db: Session = Depends(get_db),
) -> AuthTokenResponse:
    seller = db.scalar(select(Seller).where(Seller.mobile == payload.mobile))
    if seller is None or not verify_password(payload.password, seller.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="شماره موبایل یا رمز عبور نادرست است",
        )

    token = create_access_token(seller.id)
    return AuthTokenResponse(
        access_token=token,
        seller=SellerResponse.model_validate(seller),
    )


@router.get("/me", response_model=SellerResponse)
def get_me(current_seller: Seller = Depends(get_current_seller)) -> SellerResponse:
    return SellerResponse.model_validate(current_seller)
