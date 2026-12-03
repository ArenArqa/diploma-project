from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, SecretStr, field_validator, model_validator

from app.core.payment_cards import validate_expiry, validate_number
from app.schemas.common import DecimalValue, Money, Schema


class CardDetails(Schema):
    card_number: SecretStr = Field(repr=False)
    expiry: str = Field(max_length=5, repr=False)
    cvv: SecretStr = Field(repr=False)
    holder_name: str = Field(min_length=2, max_length=100, repr=False)

    @field_validator("card_number")
    @classmethod
    def valid_number(cls, value):
        return SecretStr(validate_number(value.get_secret_value()))

    @field_validator("expiry")
    @classmethod
    def valid_expiry(cls, value):
        return validate_expiry(value)

    @field_validator("cvv")
    @classmethod
    def valid_cvv(cls, value):
        raw = value.get_secret_value()
        if len(raw) != 3 or not raw.isascii() or not raw.isdigit():
            raise ValueError("CVV must contain three digits")
        return value


class CheckoutCreate(Schema):
    payment_method: Literal["card", "cash"] = "cash"
    card_details: CardDetails | None = Field(default=None, exclude=True, repr=False)
    pickup_city: str | None = Field(default=None, min_length=1, max_length=100)
    phone: str | None = Field(default=None, min_length=7, max_length=40, pattern=r"^\+?[0-9 ()-]{7,40}$")

    @model_validator(mode="after")
    def method_details(self):
        if self.payment_method == "card" and self.card_details is None:
            raise ValueError("Card details are required for a card payment")
        if self.payment_method == "cash" and self.card_details is not None:
            raise ValueError("Do not send card details for cash checkout")
        if self.phone is not None and not 7 <= sum(c.isdigit() for c in self.phone) <= 20:
            raise ValueError("Phone must contain 7 to 20 digits")
        return self


class PurchaseCreate(CheckoutCreate):
    expected_listing_id: UUID | None = None
    expected_amount_amd: Money | None = None


class ReceiptCar(Schema):
    id: UUID
    brand: str
    model: str
    year: int
    vin: str
    image_url: str | None


class PaymentRead(Schema):
    id: UUID
    user_id: UUID
    seller_id: UUID
    car_id: UUID
    listing_id: UUID
    rental_booking_id: UUID | None
    transaction_type: Literal["purchase", "rental"]
    payment_method: Literal["card", "cash"]
    amount_amd: DecimalValue
    currency: Literal["AMD"] = "AMD"
    card_last4: str | None
    card_brand: str | None
    status: Literal["paid", "pending_cash", "refunded", "cancelled"]
    reference_code: str
    pickup_city: str | None
    phone: str | None
    car: ReceiptCar
    start_date: date | None
    end_date: date | None
    booking_status: str | None = None
    rental_phase: str | None = None
    created_at: datetime
    simulation: Literal[True] = True
