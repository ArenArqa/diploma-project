from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.core import clock
from app.core.exceptions import DomainError
from app.core.payment_cards import card_brand
from app.models import Listing, Payment
from app.models.enums import ListingStatus, ListingType
from app.repositories.bookings import has_unfinished
from app.repositories.inventory import get_car, lock_inventory_owner
from app.schemas.payment import PaymentRead
from app.services.cache import invalidate_catalog
from app.services.transactions import transaction


def receipt_read(payment, booking=None):
    booking = booking if booking is not None else payment.booking
    phase = None
    if booking:
        today = clock.today()
        phase = (
            "cancelled"
            if booking.status == "cancelled"
            else "upcoming"
            if today < booking.start_date
            else "completed"
            if today > booking.end_date
            else "in_progress"
        )
    return PaymentRead(
        **{
            field: getattr(payment, field)
            for field in (
                "id",
                "user_id",
                "seller_id",
                "car_id",
                "listing_id",
                "rental_booking_id",
                "transaction_type",
                "payment_method",
                "amount_amd",
                "card_last4",
                "card_brand",
                "status",
                "reference_code",
                "pickup_city",
                "phone",
                "start_date",
                "end_date",
                "created_at",
            )
        },
        car=payment.car_snapshot,
        booking_status=booking.status if booking else None,
        rental_phase=phase,
    )


async def get_payment(session, payment_id):
    payment = await session.scalar(
        select(Payment).where(Payment.id == payment_id).options(joinedload(Payment.booking))
    )
    if payment is None:
        raise DomainError(404, "payment_not_found", "Payment not found.")
    return payment


def new_payment(actor, car, listing, data, *, booking=None, amount=None):
    last4 = brand = None
    if data.payment_method == "card":
        number = data.card_details.card_number.get_secret_value()
        if number == "4000000000000002":
            raise DomainError(
                402, "card_declined", "The demo gateway declined this test card. Try another method."
            )
        last4, brand = number[-4:], card_brand(number)
    return Payment(
        user_id=actor.id,
        seller_id=car.owner_id,
        car_id=car.id,
        listing_id=listing.id,
        rental_booking_id=booking.id if booking else None,
        transaction_type="rental" if booking else "purchase",
        payment_method=data.payment_method,
        amount_amd=amount if amount is not None else listing.price_amd,
        card_last4=last4,
        card_brand=brand,
        status="paid" if data.payment_method == "card" else "pending_cash",
        reference_code=f"AM-{clock.today().year}-{uuid4().hex[:16].upper()}",
        pickup_city=data.pickup_city or listing.city,
        phone=data.phone,
        car_snapshot={
            "id": str(car.id),
            "brand": car.model.brand.name,
            "model": car.model.name,
            "year": car.year,
            "vin": car.vin,
            "image_url": car.image_url,
        },
        start_date=booking.start_date if booking else None,
        end_date=booking.end_date if booking else None,
    )


async def purchase_car(session, actor, car_id, data):
    async with transaction(session):
        await lock_inventory_owner(session, car_id=car_id)
        car = await get_car(session, car_id, lock=True)
        existing = await session.scalar(
            select(Payment)
            .where(Payment.car_id == car.id, Payment.transaction_type == "purchase")
            .options(joinedload(Payment.booking))
        )
        if existing:
            if existing.user_id == actor.id:
                return receipt_read(existing), False
            raise DomainError(409, "car_sold", "This car has already been purchased.")
        if car.owner_id == actor.id:
            raise DomainError(403, "self_purchase", "You cannot purchase your own car.")
        listing = await session.scalar(
            select(Listing)
            .where(
                Listing.car_id == car.id,
                Listing.listing_type == ListingType.sale,
                Listing.status == ListingStatus.active,
            )
            .with_for_update()
        )
        if car.status == "sold" or not listing or not car.owner.is_active:
            raise DomainError(409, "car_unavailable", "This car is no longer available for purchase.")
        if await has_unfinished(session, car.id):
            raise DomainError(
                409, "car_reserved", "Existing rentals must finish before this car can be sold."
            )
        if (data.expected_listing_id is not None and data.expected_listing_id != listing.id) or (
            data.expected_amount_amd is not None and data.expected_amount_amd != listing.price_amd
        ):
            raise DomainError(
                409, "price_changed", "The listing or price changed. Reopen checkout to review it."
            )
        payment = new_payment(actor, car, listing, data)
        session.add(payment)
        car.status, listing.status = "sold", ListingStatus.sold
        await session.flush()
        receipt = receipt_read(await get_payment(session, payment.id))
    await invalidate_catalog()
    return receipt, True
