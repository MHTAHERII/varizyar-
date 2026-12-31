import uuid
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.security import utc_now
from app.db.base import Base
from app.models.enums import DepositStatus


def _new_uuid() -> str:
    return str(uuid.uuid4())


class Deposit(Base):
    __tablename__ = "deposits"
    __table_args__ = (UniqueConstraint("seller_id", "dedup_hash", name="uq_deposit_seller_dedup"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_uuid)
    seller_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("sellers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    card_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("cards.id", ondelete="SET NULL"), nullable=True, index=True
    )
    amount: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    last4: Mapped[str | None] = mapped_column(String(4), nullable=True)
    bank: Mapped[str | None] = mapped_column(String(64), nullable=True)
    sms_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, index=True
    )
    tracking_no: Mapped[str | None] = mapped_column(String(64), nullable=True)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    dedup_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default=DepositStatus.UNMATCHED.value, index=True
    )
    payment_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey(
            "payments.id",
            ondelete="SET NULL",
            use_alter=True,
            name="fk_deposits_payment_id",
        ),
        unique=True,
        nullable=True,
    )
