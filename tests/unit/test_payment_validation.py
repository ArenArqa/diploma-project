from datetime import date

import pytest
from pydantic import ValidationError

from app.core import clock
from app.core.payment_cards import card_brand, luhn_valid
from app.schemas.payment import CheckoutCreate


def card_payload(number="4242 4242 4242 4242", **changes):
    details = {"card_number": number, "expiry": "12/30", "cvv": "123", "holder_name": "Demo Customer"}
    details.update(changes)
    return {"payment_method": "card", "card_details": details}


@pytest.fixture(autouse=True)
def fixed_business_date(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: date(2026, 12, 3))


@pytest.mark.parametrize(
    "number,brand",
    [
        ("4242424242424242", "Visa"),
        ("5555555555554444", "Mastercard"),
        ("2222400010000008", "Mastercard"),
        ("9051000000000009", "ArCa"),
    ],
)
def test_supported_cards_and_no_secret_serialization(number, brand):
    data = CheckoutCreate(**card_payload(number))
    assert card_brand(data.card_details.card_number.get_secret_value()) == brand
    serialized = data.model_dump_json()
    assert number not in serialized and "card_details" not in serialized
    assert number not in repr(data) and "123" not in repr(data)
    assert luhn_valid(number)


@pytest.mark.parametrize(
    "changes",
    [
        {"card_number": "4242424242424241"},
        {"card_number": "378282246310005"},
        {"card_number": "0000000000000000"},
        {"card_number": "4242<script>4242"},
        {"expiry": "11/26"},
        {"expiry": "13/30"},
        {"expiry": "1/30"},
        {"expiry": "12/99"},
        {"cvv": "12"},
        {"cvv": "1234"},
        {"cvv": "abc"},
        {"holder_name": " "},
    ],
)
def test_bad_card_fields_rejected(changes):
    with pytest.raises(ValidationError):
        CheckoutCreate(**card_payload(**changes))


def test_expiry_current_month_allowed_and_card_required():
    CheckoutCreate(**card_payload(expiry="12/26"))
    with pytest.raises(ValidationError):
        CheckoutCreate(payment_method="card")
    with pytest.raises(ValidationError):
        CheckoutCreate(payment_method="cash", card_details=card_payload()["card_details"])
    with pytest.raises(ValidationError):
        CheckoutCreate(payment_method="cash", phone="-------")
