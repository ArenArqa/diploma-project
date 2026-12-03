from fastapi import APIRouter

from app.api.routes import (
    admin,
    analytics,
    auth,
    bookings,
    cars,
    health,
    listings,
    payments,
    quotes,
    reference,
    users,
    valuations,
)

router = APIRouter(prefix="/api/v1")
for module in [
    auth,
    users,
    reference,
    cars,
    listings,
    payments,
    valuations,
    quotes,
    bookings,
    analytics,
    admin,
    health,
]:
    router.include_router(module.router)
