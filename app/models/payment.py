from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, ForeignKeyConstraint, Index, Numeric, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import UUIDPK, Base, Created


class Payment(Base):
    __tablename__ = "payments"
    id: Mapped[UUIDPK]
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    seller_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    car_id: Mapped[UUID] = mapped_column(ForeignKey("cars.id", ondelete="RESTRICT"))
    listing_id: Mapped[UUID] = mapped_column(ForeignKey("listings.id", ondelete="RESTRICT"))
    rental_booking_id: Mapped[UUID | None] = mapped_column(unique=True)
    transaction_type: Mapped[str] = mapped_column(String(10))
    payment_method: Mapped[str] = mapped_column(String(4))
    amount_amd: Mapped[Decimal] = mapped_column(Numeric(14, 0))
    card_last4: Mapped[str | None] = mapped_column(String(4))
    card_brand: Mapped[str | None] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20))
    reference_code: Mapped[str] = mapped_column(String(40), unique=True)
    pickup_city: Mapped[str | None] = mapped_column(String(100))
    phone: Mapped[str | None] = mapped_column(String(40))
    car_snapshot: Mapped[dict] = mapped_column(JSONB)
    start_date: Mapped[date | None]
    end_date: Mapped[date | None]
    created_at: Mapped[Created]
    booking: Mapped["Booking | None"] = relationship(  # noqa: F821
        lazy="raise",
        back_populates="payment",
        foreign_keys=lambda: [Payment.rental_booking_id, Payment.car_id, Payment.user_id],
    )
    __table_args__ = (
        ForeignKeyConstraint(
            ["rental_booking_id", "car_id", "user_id"],
            ["bookings.id", "bookings.car_id", "bookings.renter_id"],
            ondelete="RESTRICT",
        ),
        CheckConstraint("transaction_type IN ('purchase', 'rental')", name="payment_type"),
        CheckConstraint("payment_method IN ('cash', 'card')", name="payment_method"),
        CheckConstraint("amount_amd > 0", name="payment_positive"),
        CheckConstraint("user_id <> seller_id", name="payment_not_self"),
        CheckConstraint(
            "(transaction_type = 'purchase' AND rental_booking_id IS NULL AND start_date IS NULL AND end_date IS NULL) OR "
            "(transaction_type = 'rental' AND rental_booking_id IS NOT NULL AND start_date IS NOT NULL AND end_date IS NOT NULL AND end_date >= start_date)",
            name="payment_booking_type",
        ),
        CheckConstraint(
            "(payment_method = 'cash' AND card_last4 IS NULL AND card_brand IS NULL AND status IN ('pending_cash', 'cancelled')) OR "
            "(payment_method = 'card' AND card_last4 ~ '^[0-9]{4}$' AND card_last4 IS NOT NULL "
            "AND card_brand IN ('Visa', 'Mastercard', 'ArCa') AND card_brand IS NOT NULL AND status IN ('paid', 'refunded'))",
            name="payment_details",
        ),
        Index(
            "uq_payment_purchase_car",
            "car_id",
            unique=True,
            postgresql_where=text("transaction_type = 'purchase'"),
        ),
        Index("ix_payments_user_created", "user_id", text("created_at DESC"), "id"),
        Index("ix_payments_seller_created", "seller_id", text("created_at DESC"), "id"),
    )
