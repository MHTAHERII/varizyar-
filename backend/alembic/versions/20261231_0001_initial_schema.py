"""Initial schema for VarizYar MVP entities (SRS 4.2)

Revision ID: 20261231_0001
Revises: None
Create Date: 2026-12-31
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20261231_0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "sellers",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("mobile", sa.String(length=16), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_sellers_mobile", "sellers", ["mobile"], unique=True)

    op.create_table(
        "cards",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "seller_id",
            sa.String(length=36),
            sa.ForeignKey("sellers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("card_number_encrypted", sa.Text(), nullable=False),
        sa.Column("holder_name", sa.String(length=120), nullable=False),
        sa.Column("bank", sa.String(length=64), nullable=False),
        sa.Column("last4", sa.String(length=4), nullable=False),
        sa.Column("account_last4", sa.String(length=4), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_cards_seller_id", "cards", ["seller_id"])
    op.create_index("ix_cards_last4", "cards", ["last4"])
    op.create_index("ix_cards_account_last4", "cards", ["account_last4"])

    op.create_table(
        "stores",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "seller_id",
            sa.String(length=36),
            sa.ForeignKey("sellers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "card_id",
            sa.String(length=36),
            sa.ForeignKey("cards.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("api_key_hash", sa.String(length=64), nullable=False),
        sa.Column("api_key_prefix", sa.String(length=24), nullable=False),
        sa.Column("webhook_url", sa.String(length=500), nullable=True),
        sa.Column("webhook_secret_encrypted", sa.Text(), nullable=False),
        sa.Column("expiry_minutes", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_stores_seller_id", "stores", ["seller_id"])
    op.create_index("ix_stores_card_id", "stores", ["card_id"])
    op.create_index("ix_stores_api_key_hash", "stores", ["api_key_hash"], unique=True)

    op.create_table(
        "device_tokens",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "seller_id",
            sa.String(length=36),
            sa.ForeignKey("sellers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("token_prefix", sa.String(length=24), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_device_tokens_seller_id", "device_tokens", ["seller_id"])
    op.create_index("ix_device_tokens_token_hash", "device_tokens", ["token_hash"], unique=True)

    op.create_table(
        "deposits",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "seller_id",
            sa.String(length=36),
            sa.ForeignKey("sellers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "card_id",
            sa.String(length=36),
            sa.ForeignKey("cards.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("amount", sa.BigInteger(), nullable=False),
        sa.Column("last4", sa.String(length=4), nullable=True),
        sa.Column("bank", sa.String(length=64), nullable=True),
        sa.Column("sms_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("tracking_no", sa.String(length=64), nullable=True),
        sa.Column("raw_text", sa.Text(), nullable=False),
        sa.Column("dedup_hash", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("payment_id", sa.String(length=36), nullable=True, unique=True),
        sa.UniqueConstraint("seller_id", "dedup_hash", name="uq_deposit_seller_dedup"),
    )
    op.create_index("ix_deposits_seller_id", "deposits", ["seller_id"])
    op.create_index("ix_deposits_card_id", "deposits", ["card_id"])
    op.create_index("ix_deposits_amount", "deposits", ["amount"])
    op.create_index("ix_deposits_received_at", "deposits", ["received_at"])
    op.create_index("ix_deposits_dedup_hash", "deposits", ["dedup_hash"])
    op.create_index("ix_deposits_status", "deposits", ["status"])

    op.create_table(
        "payments",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "store_id",
            sa.String(length=36),
            sa.ForeignKey("stores.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "card_id",
            sa.String(length=36),
            sa.ForeignKey("cards.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("order_ref", sa.String(length=128), nullable=False),
        sa.Column("base_amount", sa.BigInteger(), nullable=False),
        sa.Column("unique_amount", sa.BigInteger(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "deposit_id",
            sa.String(length=36),
            sa.ForeignKey("deposits.id", ondelete="SET NULL", name="fk_payments_deposit_id"),
            nullable=True,
            unique=True,
        ),
    )
    op.create_index("ix_payments_store_id", "payments", ["store_id"])
    op.create_index("ix_payments_card_id", "payments", ["card_id"])
    op.create_index("ix_payments_order_ref", "payments", ["order_ref"])
    op.create_index("ix_payments_status", "payments", ["status"])
    op.create_index("ix_payments_created_at", "payments", ["created_at"])
    op.create_index("ix_payments_expires_at", "payments", ["expires_at"])
    op.create_index(
        "ix_payments_card_unique_status",
        "payments",
        ["card_id", "unique_amount", "status"],
    )
    op.create_index(
        "uq_payments_active_store_order_ref",
        "payments",
        ["store_id", "order_ref"],
        unique=True,
        sqlite_where=sa.text("status IN ('pending', 'confirmed')"),
        postgresql_where=sa.text("status IN ('pending', 'confirmed')"),
    )

    with op.batch_alter_table("deposits") as batch_op:
        batch_op.create_foreign_key(
            "fk_deposits_payment_id",
            "payments",
            ["payment_id"],
            ["id"],
            ondelete="SET NULL",
        )

    op.create_table(
        "amount_reservations",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "card_id",
            sa.String(length=36),
            sa.ForeignKey("cards.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("unique_amount", sa.BigInteger(), nullable=False),
        sa.Column(
            "payment_id",
            sa.String(length=36),
            sa.ForeignKey("payments.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("release_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "card_id",
            "unique_amount",
            name="uq_amount_reservation_card_amount",
        ),
    )
    op.create_index("ix_amount_reservations_card_id", "amount_reservations", ["card_id"])
    op.create_index("ix_amount_reservations_release_at", "amount_reservations", ["release_at"])

    op.create_table(
        "webhook_deliveries",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "payment_id",
            sa.String(length=36),
            sa.ForeignKey("payments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("attempt", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("response_code", sa.Integer(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_webhook_deliveries_payment_id", "webhook_deliveries", ["payment_id"])
    op.create_index("ix_webhook_deliveries_status", "webhook_deliveries", ["status"])
    op.create_index("ix_webhook_deliveries_next_retry_at", "webhook_deliveries", ["next_retry_at"])


def downgrade() -> None:
    op.drop_table("webhook_deliveries")
    op.drop_table("amount_reservations")
    with op.batch_alter_table("deposits") as batch_op:
        batch_op.drop_constraint("fk_deposits_payment_id", type_="foreignkey")
    op.drop_table("payments")
    op.drop_table("deposits")
    op.drop_table("device_tokens")
    op.drop_table("stores")
    op.drop_table("cards")
    op.drop_table("sellers")
