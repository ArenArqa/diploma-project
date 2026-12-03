import pytest
from sqlalchemy import func, select, text

from app.models import Booking, Car, Listing, Payment
from scripts.seed_demo import seed
from scripts.vehicle_photo_sets import model_photo_sets

pytestmark = pytest.mark.integration


async def test_fresh_seed_has_144_exclusive_reviewed_vehicle_galleries(db, client, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setenv("DEMO_PASSWORD", "GallerySeedTest123!")
    await seed(get_settings().database_url, reset=True)
    async with db() as session:
        counts = dict(
            (
                await session.execute(
                    select(Listing.listing_type, func.count()).group_by(Listing.listing_type)
                )
            ).all()
        )
        assert counts == {"sale": 120, "rent": 24}
        cars = (await session.scalars(select(Car))).all()
        assert len(cars) == 144 and all(1 <= len(car.images) <= 4 for car in cars)
        assert all(car.image_url == car.images[0] for car in cars)
        assert len({url for car in cars for url in car.images}) == 180
        assert await session.scalar(select(func.count()).select_from(Payment)) == 0
        assert await session.scalar(select(func.count()).select_from(Booking)) == 48
        assert (
            await session.scalar(
                text(
                    "SELECT count(DISTINCT url) FROM cars CROSS JOIN LATERAL jsonb_array_elements_text(images) AS image(url)"
                )
            )
            == 180
        )
        groups = {group["id"]: group for sets in model_photo_sets().values() for group in sets}
        assert len({car.photo_set_id for car in cars}) == 144
        for car in cars:
            group = groups[car.photo_set_id]
            assert car.images == group["images"]
            assert (car.color, car.body_type) == (group["color"], group["body_type"])
        original = {car.id: car.images for car in cars}
    sale = (await client.get("/api/v1/listings?listing_type=sale")).json()
    assert sale["total"] == 120 and all(1 <= len(item["car"]["images"]) <= 4 for item in sale["items"])
    await seed(get_settings().database_url)
    async with db() as session:
        assert {car.id: car.images for car in (await session.scalars(select(Car))).all()} == original
