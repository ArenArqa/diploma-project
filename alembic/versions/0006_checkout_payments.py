"""Atomic sale/rental checkout, persistent receipts, and terminal car status."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0006_checkout_payments"
down_revision = "0005_car_images"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("cars", sa.Column("status", sa.String(12), nullable=False, server_default="available"))
    op.create_check_constraint("car_status", "cars", "status IN ('available', 'sold')")
    op.execute(
        "UPDATE cars SET status = 'sold' WHERE id IN (SELECT car_id FROM listings WHERE status = 'sold')"
    )
    op.create_unique_constraint("uq_booking_payment_identity", "bookings", ["id", "car_id", "renter_id"])
    op.create_table(
        "payments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("seller_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("car_id", sa.Uuid(), sa.ForeignKey("cars.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("listing_id", sa.Uuid(), sa.ForeignKey("listings.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("rental_booking_id", sa.Uuid(), unique=True),
        sa.Column("transaction_type", sa.String(10), nullable=False),
        sa.Column("payment_method", sa.String(4), nullable=False),
        sa.Column("amount_amd", sa.Numeric(14, 0), nullable=False),
        sa.Column("card_last4", sa.String(4)),
        sa.Column("card_brand", sa.String(20)),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("reference_code", sa.String(40), nullable=False, unique=True),
        sa.Column("pickup_city", sa.String(100)),
        sa.Column("phone", sa.String(40)),
        sa.Column("car_snapshot", postgresql.JSONB(), nullable=False),
        sa.Column("start_date", sa.Date()),
        sa.Column("end_date", sa.Date()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(
            ["rental_booking_id", "car_id", "user_id"],
            ["bookings.id", "bookings.car_id", "bookings.renter_id"],
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("transaction_type IN ('purchase', 'rental')", name="payment_type"),
        sa.CheckConstraint("payment_method IN ('cash', 'card')", name="payment_method"),
        sa.CheckConstraint("amount_amd > 0", name="payment_positive"),
        sa.CheckConstraint("user_id <> seller_id", name="payment_not_self"),
        sa.CheckConstraint(
            "(transaction_type = 'purchase' AND rental_booking_id IS NULL AND start_date IS NULL AND end_date IS NULL) OR "
            "(transaction_type = 'rental' AND rental_booking_id IS NOT NULL AND start_date IS NOT NULL AND end_date IS NOT NULL AND end_date >= start_date)",
            name="payment_booking_type",
        ),
        sa.CheckConstraint(
            "(payment_method = 'cash' AND card_last4 IS NULL AND card_brand IS NULL AND status IN ('pending_cash', 'cancelled')) OR "
            "(payment_method = 'card' AND card_last4 ~ '^[0-9]{4}$' AND card_last4 IS NOT NULL "
            "AND card_brand IN ('Visa', 'Mastercard', 'ArCa') AND card_brand IS NOT NULL AND status IN ('paid', 'refunded'))",
            name="payment_details",
        ),
    )
    op.create_index(
        "uq_payment_purchase_car",
        "payments",
        ["car_id"],
        unique=True,
        postgresql_where=sa.text("transaction_type = 'purchase'"),
    )
    op.create_index("ix_payments_user_created", "payments", ["user_id", sa.text("created_at DESC"), "id"])
    op.create_index("ix_payments_seller_created", "payments", ["seller_id", sa.text("created_at DESC"), "id"])


def downgrade():
    op.drop_table("payments")
    op.drop_constraint("uq_booking_payment_identity", "bookings", type_="unique")
    op.drop_constraint(op.f("ck_cars_car_status"), "cars", type_="check")
    op.drop_column("cars", "status")
