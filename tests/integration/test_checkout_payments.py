import asyncio
from decimal import Decimal

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

from app.core import clock
from app.models import Booking, Car, Listing, Payment
from tests.factories import make_quote

pytestmark = pytest.mark.integration


def checkout(method="cash", number="4242424242424242"):
    result = {"payment_method": method, "pickup_city": "Yerevan", "phone": "+374 99 123456"}
    if method == "card":
        result["card_details"] = {
            "card_number": number,
            "expiry": f"12/{(clock.today().year + 2) % 100:02d}",
            "cvv": "123",
            "holder_name": "Demo Customer",
        }
    return result


@pytest.mark.parametrize("method", ["cash", "card"])
async def test_purchase_receipt_history_visibility_and_no_relisting(client, db, inventory, headers, method):
    path = f"/api/v1/cars/{inventory.cars[2]}/purchase"
    # Prime the catalog cache before selling.
    await client.get("/api/v1/listings?listing_type=sale")
    preview = await client.get(f"/api/v1/cars/{inventory.cars[2]}/checkout", headers=headers["outsider"])
    assert preview.status_code == 200 and len(preview.json()["vin"]) == 17
    result = await client.post(path, headers=headers["outsider"], json=checkout(method))
    assert result.status_code == 201, result.text
    receipt = result.json()
    assert receipt["status"] == ("paid" if method == "card" else "pending_cash")
    assert receipt["amount_amd"] == "8000000"
    assert receipt["transaction_type"] == "purchase" and receipt["simulation"] is True
    assert receipt["card_last4"] == ("4242" if method == "card" else None)
    assert receipt["reference_code"].startswith(f"AM-{clock.today().year}-")
    assert "4242424242424242" not in result.text and "cvv" not in result.text
    async with db() as session:
        assert (await session.get(Car, inventory.cars[2])).status == "sold"
        assert (await session.get(Listing, inventory.listings[2])).status == "sold"
    assert (await client.get("/api/v1/listings?listing_type=sale")).json()["total"] == 0
    assert (await client.post(path, headers=headers["outsider"], json=checkout(method))).status_code == 200
    assert (await client.post(path, headers=headers["dealer"], json=checkout())).status_code == 409
    history = (await client.get("/api/v1/payments/my", headers=headers["outsider"])).json()
    assert history["total"] == 1 and history["items"][0]["id"] == receipt["id"]
    assert (await client.get("/api/v1/payments/my", headers=headers["dealer"])).json()["total"] == 0
    assert (await client.get("/api/v1/payments/received", headers=headers["user"])).json()["total"] == 1
    assert (await client.get("/api/v1/payments/received", headers=headers["dealer"])).json()["total"] == 0
    assert (await client.get("/api/v1/payments/received", headers=headers["admin"])).json()["total"] == 1
    receipt_path = f"/api/v1/payments/{receipt['id']}"
    assert (await client.get(receipt_path, headers=headers["user"])).status_code == 200
    assert (await client.get(receipt_path, headers=headers["dealer"])).status_code == 404
    assert (await client.get(receipt_path)).status_code == 401
    relist = await client.post(
        "/api/v1/listings",
        headers=headers["user"],
        json={
            "car_id": str(inventory.cars[2]),
            "listing_type": "sale",
            "title": "Sell again",
            "city": "Yerevan",
            "price_amd": "1",
        },
    )
    assert relist.status_code == 409


async def test_competing_buyers_and_retry_only_create_one_payment(client, db, inventory, headers):
    path = f"/api/v1/cars/{inventory.cars[2]}/purchase"
    results = await asyncio.gather(
        *[
            client.post(
                path, headers=headers["outsider"] if i % 2 else headers["dealer"], json=checkout("card")
            )
            for i in range(20)
        ]
    )
    assert [r.status_code for r in results].count(201) == 1
    assert all(r.status_code in (200, 201, 409) for r in results)
    assert len({r.json()["id"] for r in results if r.status_code < 300}) == 1
    async with db() as session:
        assert await session.scalar(select(func.count()).select_from(Payment)) == 1


async def test_decline_invalid_stale_and_self_purchase_are_atomic(client, db, inventory, headers):
    path = f"/api/v1/cars/{inventory.cars[2]}/purchase"
    assert (await client.post(path, json=checkout())).status_code == 401
    assert (await client.post(path, headers=headers["user"], json=checkout())).status_code == 403
    rejected = await client.post(path, headers=headers["outsider"], json=checkout("card", "4000000000000002"))
    assert rejected.status_code == 402, rejected.text
    malformed = await client.post(
        path, headers=headers["outsider"], json=checkout("card", "4242424242424241")
    )
    assert malformed.status_code == 422 and "4242424242424241" not in malformed.text
    stale = await client.post(
        path, headers=headers["outsider"], json={**checkout(), "expected_amount_amd": "1"}
    )
    assert stale.status_code == 409 and stale.json()["error"]["code"] == "price_changed"
    assert (
        await client.post(
            f"/api/v1/cars/{inventory.cars[0]}/purchase", headers=headers["user"], json=checkout()
        )
    ).status_code == 409
    async with db() as session:
        assert await session.scalar(select(func.count()).select_from(Payment)) == 0
        assert (await session.get(Car, inventory.cars[2])).status == "available"
        assert (await session.get(Listing, inventory.listings[2])).status == "active"


@pytest.mark.parametrize("method", ["cash", "card"])
async def test_rental_payment_frozen_quote_retry_cancellation(client, db, inventory, headers, method):
    quote = await make_quote(client, headers["user"], inventory.listings[0])
    await client.patch(
        f"/api/v1/listings/{inventory.listings[0]}", headers=headers["dealer"], json={"price_amd": "90000"}
    )
    data = {**checkout(method), "quote_id": quote["id"]}
    result = await client.post("/api/v1/bookings", headers=headers["user"], json=data)
    assert result.status_code == 201, result.text
    booking = result.json()
    payment = booking["payment"]
    assert payment["rental_booking_id"] == booking["id"]
    assert payment["amount_amd"] == quote["total_price_amd"]
    assert payment["start_date"] == quote["start_date"] and payment["rental_phase"] == "upcoming"
    again = await client.post("/api/v1/bookings", headers=headers["user"], json=data)
    assert again.status_code == 200 and again.json()["payment"]["id"] == payment["id"]
    assert (await client.get("/api/v1/me/bookings", headers=headers["user"])).json()["items"][0]["payment"][
        "id"
    ] == payment["id"]
    cancelled = await client.post(
        f"/api/v1/bookings/{booking['id']}/cancel", headers=headers["user"], json={}
    )
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["payment"]["status"] == ("refunded" if method == "card" else "cancelled")
    history = (await client.get("/api/v1/payments/my", headers=headers["user"])).json()
    assert history["items"][0]["rental_phase"] == "cancelled"
    assert (await client.post("/api/v1/bookings", headers=headers["user"], json=data)).json()["payment"][
        "status"
    ] == history["items"][0]["status"]
    async with db() as session:
        assert await session.scalar(select(func.count()).select_from(Booking)) == 1
        assert await session.scalar(select(func.count()).select_from(Payment)) == 1


async def test_declined_rental_and_overlap_leave_no_orphan_payment(client, db, inventory, headers):
    quote = await make_quote(client, headers["user"], inventory.listings[0])
    result = await client.post(
        "/api/v1/bookings",
        headers=headers["user"],
        json={**checkout("card", "4000000000000002"), "quote_id": quote["id"]},
    )
    assert result.status_code == 402
    async with db() as session:
        assert await session.scalar(select(func.count()).select_from(Booking)) == 0
        assert await session.scalar(select(func.count()).select_from(Payment)) == 0
    quotes = [quote, await make_quote(client, headers["outsider"], inventory.listings[0])]
    results = await asyncio.gather(
        *[
            client.post(
                "/api/v1/bookings", headers=headers[actor], json={**checkout("card"), "quote_id": q["id"]}
            )
            for actor, q in zip(("user", "outsider"), quotes, strict=True)
        ]
    )
    assert sorted(r.status_code for r in results) == [201, 409]
    async with db() as session:
        assert await session.scalar(select(func.count()).select_from(Payment)) == 1


async def test_payment_database_constraints_and_immutable_snapshot(client, db, inventory, headers):
    result = await client.post(
        f"/api/v1/cars/{inventory.cars[2]}/purchase", headers=headers["outsider"], json=checkout("card")
    )
    assert result.status_code == 201, result.text
    receipt = result.json()
    async with db() as session, session.begin():
        car = await session.get(Car, inventory.cars[2])
        car.year = 2001
    unchanged = (await client.get(f"/api/v1/payments/{receipt['id']}", headers=headers["outsider"])).json()
    assert unchanged["car"] == receipt["car"]
    for sql in (
        "amount_amd = 0",
        "status = 'pending_cash'",
        "rental_booking_id = NULL, transaction_type = 'rental'",
    ):
        with pytest.raises(IntegrityError):
            async with db() as session, session.begin():
                await session.execute(
                    text(f"UPDATE payments SET {sql} WHERE id = :id"), {"id": receipt["id"]}
                )
    async with db() as session:
        payment = await session.get(Payment, receipt["id"])
        assert payment.amount_amd == Decimal("8000000")


async def test_database_purchase_uniqueness_and_rental_payment_identity(client, db, inventory, headers):
    from uuid import uuid4

    from sqlalchemy import insert

    sale = await client.post(
        f"/api/v1/cars/{inventory.cars[2]}/purchase", headers=headers["outsider"], json=checkout()
    )
    assert sale.status_code == 201
    async with db() as session:
        payment = await session.get(Payment, sale.json()["id"])
        values = {column.name: getattr(payment, column.name) for column in Payment.__table__.columns}
    values.update(id=uuid4(), reference_code="AM-TEST-DUPLICATE")
    with pytest.raises(IntegrityError, match="uq_payment_purchase_car"):
        async with db() as session, session.begin():
            await session.execute(insert(Payment).values(**values))
    quote = await make_quote(client, headers["user"], inventory.listings[0])
    rental = await client.post(
        "/api/v1/bookings", headers=headers["user"], json={**checkout(), "quote_id": quote["id"]}
    )
    assert rental.status_code == 201
    with pytest.raises(IntegrityError):
        async with db() as session, session.begin():
            await session.execute(
                text("UPDATE payments SET user_id = :user WHERE id = :id"),
                {"user": inventory.outsider.id, "id": rental.json()["payment"]["id"]},
            )


async def test_order_history_paginates(client, inventory, headers):
    await client.post(
        f"/api/v1/cars/{inventory.cars[2]}/purchase", headers=headers["outsider"], json=checkout()
    )
    quote = await make_quote(client, headers["outsider"], inventory.listings[0])
    await client.post(
        "/api/v1/bookings", headers=headers["outsider"], json={**checkout(), "quote_id": quote["id"]}
    )
    pages = [
        (await client.get(f"/api/v1/payments/my?limit=1&offset={offset}", headers=headers["outsider"])).json()
        for offset in (0, 1)
    ]
    assert all(page["total"] == 2 and len(page["items"]) == 1 for page in pages)
    assert pages[0]["items"][0]["id"] != pages[1]["items"][0]["id"]
