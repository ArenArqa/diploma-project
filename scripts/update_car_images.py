"""Repair stock galleries using reviewed vehicle identities; preserve customer data/uploads."""

import asyncio
import hashlib
import json
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.models import Brand, Car, CarModel, Payment
from app.services.cache import invalidate_catalog
from scripts.install_car_photos import ROOT, UPLOADS, install_photos
from scripts.vehicle_photo_sets import model_photo_sets


def model_photo_urls():
    return {
        key: [url for group in groups for url in group["images"]]
        for key, groups in model_photo_sets().items()
    }


def stable_car_id(model_id, index):
    return uuid.uuid5(uuid.NAMESPACE_URL, f"autometric-demo/car/{model_id}/{index}")


async def assign_model_photos(session):
    registry = model_photo_sets()
    groups = {group["id"]: group for choices in registry.values() for group in choices}
    legacy = json.loads((ROOT / "data/legacy_car_photo_paths.json").read_text())
    managed = {"/uploads/cars/" + name for name in legacy}
    managed.update(url for group in groups.values() for url in group["images"])
    rows = (
        await session.execute(
            select(Car, Brand.slug, CarModel.slug)
            .join(CarModel, Car.model_id == CarModel.id)
            .join(Brand, CarModel.brand_id == Brand.id)
            .order_by(Car.model_id, Car.id)
            .with_for_update(of=Car)
        )
    ).all()
    used, pending, changed = set(), [], 0
    for car, brand, model in rows:
        current = car.images or ([car.image_url] if car.image_url else [])
        custom = [url for url in current if url not in managed and not url.startswith("/uploads/cars/demo-")]
        if custom:
            # Never attach stock angles to a seller-provided physical vehicle.
            if car.images != custom or car.photo_set_id or car.image_url != custom[0]:
                car.images, car.image_url, car.photo_set_id = custom, custom[0], None
                changed += 1
            continue
        choices = registry.get((brand, model))
        if not choices:
            raise ValueError(f"No reviewed vehicle sets for {brand}/{model}")
        group = groups.get(car.photo_set_id)
        if group and group in choices and group["id"] not in used and current == group["images"]:
            used.add(group["id"])
            if (
                car.color != group["color"]
                or car.body_type != group["body_type"]
                or car.image_url != current[0]
            ):
                car.color, car.body_type, car.image_url = group["color"], group["body_type"], current[0]
                changed += 1
            continue
        car.photo_set_id = None
        pending.append((car, choices))
    await session.flush()  # Release invalid unique assignments before assigning identities.
    for car, choices in pending:
        preferred = next(
            (group for index, group in enumerate(choices) if car.id == stable_car_id(car.model_id, index)),
            None,
        )
        group = (
            preferred
            if preferred and preferred["id"] not in used
            else next((group for group in choices if group["id"] not in used), None)
        )
        if group is None:
            raise ValueError("Reviewed vehicle sets exhausted. Refusing reuse or unrelated filler photos.")
        car.photo_set_id, car.images = group["id"], group["images"]
        car.image_url, car.color, car.body_type = car.images[0], group["color"], group["body_type"]
        used.add(group["id"])
        changed += 1
    await session.flush()
    return changed


async def retire_legacy_photos(session):
    """Delete only archived, checksum-matching stock files no longer referenced anywhere."""
    referenced = set()
    for cover, gallery in (await session.execute(select(Car.image_url, Car.images))).all():
        referenced.update(gallery or [])
        referenced.add(cover)
    for snapshot in (await session.scalars(select(Payment.car_snapshot))).all():
        referenced.add(snapshot.get("image_url"))
    removed = 0
    for name, digest in json.loads((ROOT / "data/legacy_car_photo_paths.json").read_text()).items():
        path = UPLOADS / name
        if (
            "/uploads/cars/" + name not in referenced
            and path.is_file()
            and hashlib.sha256(path.read_bytes()).hexdigest() == digest
        ):
            path.unlink()
            removed += 1
    return removed


async def update():
    install_photos()
    engine = create_async_engine(get_settings().database_url)
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            async with session.begin():
                changed = await assign_model_photos(session)
            removed = await retire_legacy_photos(session)
        await invalidate_catalog()
        print(
            f"Repaired {changed} galleries; retired {removed} unreferenced legacy photos. Accounts, orders and uploads preserved."
        )
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(update())
