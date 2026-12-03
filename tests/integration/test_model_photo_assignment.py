import pytest
from sqlalchemy import select

from app.models import Car
from scripts.update_car_images import assign_model_photos
from scripts.vehicle_photo_sets import model_photo_sets

pytestmark = pytest.mark.integration


async def test_assignment_repairs_mixed_galleries_aligns_color_and_preserves_uploads(db, inventory):
    custom_url = "/uploads/cars/0123456789abcdef0123456789abcdef.jpg"
    async with db() as session, session.begin():
        managed = await session.get(Car, inventory.cars[0])
        managed.image_url = "/uploads/cars/toyota/corolla_1.jpg"
        managed.images = [managed.image_url, "/uploads/cars/toyota/corolla_4.jpg"]
        managed.color = "Pink"
        custom = await session.get(Car, inventory.cars[2])
        custom.image_url = custom_url
        custom.images = [custom_url]
    async with db() as session, session.begin():
        assert await assign_model_photos(session) == 2
    async with db() as session, session.begin():
        assert await assign_model_photos(session) == 0
        cars = (await session.scalars(select(Car))).all()
        groups = {group["id"]: group for group in model_photo_sets()[("toyota", "corolla")]}
        assigned = [car for car in cars if car.id != inventory.cars[2]]
        assert len({car.photo_set_id for car in assigned}) == 2
        assert len({url for car in assigned for url in car.images}) == sum(
            len(car.images) for car in assigned
        )
        for car in assigned:
            group = groups[car.photo_set_id]
            assert car.images == group["images"] and car.image_url == car.images[0]
            assert (car.color, car.body_type) == (group["color"], group["body_type"])
        custom = await session.get(Car, inventory.cars[2])
        assert custom.image_url == custom_url and custom.photo_set_id is None
    # Corrupt a previously assigned gallery with a different vehicle's angle.
    async with db() as session, session.begin():
        first, second = [await session.get(Car, key) for key in inventory.cars[:2]]
        first.images = [first.image_url, second.image_url]
        second.color = "Wrong"
    async with db() as session, session.begin():
        assert await assign_model_photos(session) == 2
    async with db() as session, session.begin():
        assert await assign_model_photos(session) == 0
