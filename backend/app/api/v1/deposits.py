from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.api.deps import get_current_seller, get_webhook_http_post
from app.db.session import get_db
from app.models import Deposit, DepositStatus, Seller
from app.schemas.deposit import (
    DepositAssignRequest,
    DepositAssignResponse,
    DepositResponse,
)
from app.services.matching_service import (
    DepositNotFoundError,
    DepositStateError,
    PaymentNotFoundError,
    PaymentStateError,
    assign_deposit_manually,
    reject_deposit,
)
from app.services.webhook_service import (
    HttpPostCallable,
    dispatch_initial_webhook_in_background,
)

router = APIRouter(prefix="/deposits", tags=["Deposits"])


@router.get("", response_model=list[DepositResponse])
def list_deposits(
    status_filter: DepositStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_seller: Seller = Depends(get_current_seller),
    db: Session = Depends(get_db),
) -> list[DepositResponse]:
    """List deposits (e.g. ?status=unmatched for manual review queue, FR-23)."""
    stmt = select(Deposit).where(Deposit.seller_id == current_seller.id)
    if status_filter is not None:
        stmt = stmt.where(Deposit.status == status_filter.value)

    deposits = db.scalars(
        stmt.order_by(Deposit.received_at.desc()).limit(limit).offset(offset)
    ).all()
    return [DepositResponse.model_validate(dep) for dep in deposits]


@router.post("/{deposit_id}/assign", response_model=DepositAssignResponse)
def assign_deposit(
    deposit_id: str,
    payload: DepositAssignRequest,
    background_tasks: BackgroundTasks,
    current_seller: Seller = Depends(get_current_seller),
    db: Session = Depends(get_db),
    http_post: HttpPostCallable = Depends(get_webhook_http_post),
) -> DepositAssignResponse:
    """Manually assign an unmatched deposit to a payment & dispatch webhook (FR-18)."""
    try:
        deposit, payment = assign_deposit_manually(
            db,
            seller=current_seller,
            deposit_id=deposit_id,
            payment_id=payload.payment_id,
        )
    except (DepositNotFoundError, PaymentNotFoundError) as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except (DepositStateError, PaymentStateError) as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    bind = db.get_bind()
    session_factory = sessionmaker(
        bind=bind, autocommit=False, autoflush=False, expire_on_commit=False
    )
    background_tasks.add_task(
        dispatch_initial_webhook_in_background,
        payment.id,
        session_factory=session_factory,
        http_post=http_post,
    )

    return DepositAssignResponse(
        deposit=DepositResponse.model_validate(deposit),
        payment_id=payment.id,
        payment_status=payment.status,
        confirmed_at=payment.confirmed_at,
    )


@router.post("/{deposit_id}/reject", response_model=DepositResponse)
def reject_unmatched_deposit(
    deposit_id: str,
    current_seller: Seller = Depends(get_current_seller),
    db: Session = Depends(get_db),
) -> DepositResponse:
    """Mark an unmatched deposit as rejected (FR-18)."""
    try:
        deposit = reject_deposit(db, seller=current_seller, deposit_id=deposit_id)
    except DepositNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except DepositStateError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    return DepositResponse.model_validate(deposit)
