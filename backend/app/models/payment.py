import uuid
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.security import utc_now
from app.db.base import Base
from app.models.enums import PaymentStatus


def _new_uuid() -> str:
    return str(uuid.uuid4())


class Payment(Base):
    __tablename__ = "payments"
    __table_args__ = (
        Index(
            "uq_payments_active_store_order_ref",
            "store_id",
            "order_ref",
            unique=True,
            sqlite_where=text("status IN ('pending', 'confirmed')"),
            postgresql_where=text("status IN ('pending', 'confirmed')"),
        ),
        Index("ix_payments_card_unique_status", "card_id", "unique_amount", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_uuid)
    store_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("stores.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    card_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("cards.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    order_ref: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    base_amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    unique_amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default=PaymentStatus.PENDING.value, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, index=True
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deposit_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("deposits.id", ondelete="SET NULL", name="fk_payments_deposit_id"),
        unique=True,
        nullable=True,
    )


class AmountReservation(Base):
    __tablename__ = "amount_reservations"
    __table_args__ = (
        UniqueConstraint(
            "card_id",
            "unique_amount",
            name="uq_amount_reservation_card_amount",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_uuid)
    card_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("cards.id", ondelete="CASCADE"), nullable=False, index=True
    )
    unique_amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    payment_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("payments.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    release_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
