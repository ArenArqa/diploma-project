from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.api.dependencies import Actor, Session
from app.core.exceptions import DomainError
from app.models import Listing, Payment
from app.models.enums import ListingStatus, Role
from app.repositories.inventory import get_car, get_listing
from app.schemas.common import OffsetQuery, Page, Schema
from app.schemas.listing import ListingRead
from app.schemas.payment import PaymentRead, PurchaseCreate
from app.services.inventory import listing_read, offset_page
from app.services.payments import get_payment, purchase_car, receipt_read

router = APIRouter(tags=["Checkout & payments"])


class CheckoutPreview(Schema):
    listing: ListingRead
    vin: str
    simulation: bool = True


@router.get("/cars/{car_id}/checkout", response_model=CheckoutPreview)
async def checkout_preview(car_id: UUID, actor: Actor, session: Session):
    car = await get_car(session, car_id)
    listing_id = await session.scalar(
        select(Listing.id).where(Listing.car_id == car.id, Listing.status == ListingStatus.active)
    )
    if not listing_id or car.status == "sold" or not car.owner.is_active:
        raise DomainError(409, "car_unavailable", "This car is no longer available. Refresh the marketplace.")
    return CheckoutPreview(listing=listing_read(await get_listing(session, listing_id)), vin=car.vin)


@router.post("/cars/{car_id}/purchase", response_model=PaymentRead, status_code=201)
async def purchase(car_id: UUID, data: PurchaseCreate, actor: Actor, session: Session, response: Response):
    receipt, created = await purchase_car(session, actor, car_id, data)
    response.status_code = 201 if created else 200
    return receipt


@router.get("/payments/my", response_model=Page[PaymentRead])
async def my_payments(actor: Actor, session: Session, params: Annotated[OffsetQuery, Query()]):
    query = select(Payment).where(Payment.user_id == actor.id).options(joinedload(Payment.booking))
    return await offset_page(
        session,
        query.order_by(Payment.created_at.desc(), Payment.id.desc()),
        PaymentRead,
        params,
        receipt_read,
    )


@router.get("/payments/received", response_model=Page[PaymentRead])
async def received_payments(actor: Actor, session: Session, params: Annotated[OffsetQuery, Query()]):
    query = select(Payment).options(joinedload(Payment.booking))
    if actor.role != Role.admin:
        query = query.where(Payment.seller_id == actor.id)
    return await offset_page(
        session,
        query.order_by(Payment.created_at.desc(), Payment.id.desc()),
        PaymentRead,
        params,
        receipt_read,
    )


@router.get("/payments/{payment_id}", response_model=PaymentRead)
async def receipt(payment_id: UUID, actor: Actor, session: Session):
    payment = await get_payment(session, payment_id)
    if actor.id not in (payment.user_id, payment.seller_id) and actor.role != Role.admin:
        raise DomainError(404, "payment_not_found", "Payment not found.")
    return receipt_read(payment)
