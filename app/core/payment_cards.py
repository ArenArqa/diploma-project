"""Local demonstration gateway rules; no network calls or real money movement."""

import re

from app.core import clock


def luhn_valid(number: str) -> bool:
    digits = [int(char) for char in number]
    return (
        bool(digits)
        and sum(
            digit if index % 2 == 0 else (digit * 2 - 9 if digit > 4 else digit * 2)
            for index, digit in enumerate(reversed(digits))
        )
        % 10
        == 0
    )


def card_brand(number: str) -> str:
    if number.startswith("4") and len(number) in (13, 16, 19):
        return "Visa"
    if len(number) == 16 and (51 <= int(number[:2]) <= 55 or 2221 <= int(number[:4]) <= 2720):
        return "Mastercard"
    # A deliberately documented simulator prefix, not a live issuer lookup.
    if number.startswith("9051") and len(number) == 16:
        return "ArCa"
    raise ValueError("Use a supported Visa, Mastercard, or demo ArCa card")


def validate_number(value: str) -> str:
    if not re.fullmatch(r"[0-9 -]{13,25}", value):
        raise ValueError("Enter a card number using digits and optional spaces or hyphens")
    number = re.sub(r"[ -]", "", value)
    if not 13 <= len(number) <= 19 or not luhn_valid(number):
        raise ValueError("The card number checksum is invalid")
    card_brand(number)
    return number


def validate_expiry(value: str) -> str:
    if not re.fullmatch(r"(0[1-9]|1[0-2])/[0-9]{2}", value):
        raise ValueError("Use MM/YY for the expiry date")
    month, year = int(value[:2]), 2000 + int(value[3:])
    today = clock.today()
    if (year, month) < (today.year, today.month) or year > today.year + 25:
        raise ValueError("The expiry date must be current and within 25 years")
    return value
