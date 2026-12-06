"""Add illustrative inspections only to known demo cars; preserve seller reports."""

import asyncio
import uuid

from sqlalchemy import select

from app.core.database import session_factory
from app.models import Car, CarModel
from app.services.cache import invalidate_catalog

SAMPLES = [
    ("front_bumper", "Front Bumper", 50, 12, "minor", "Light parking scratch, approximately 3 cm."),
    (
        "right_rear_door",
        "Rear Right Door",
        70,
        59,
        "moderate",
        "Cosmetic dent, approximately 4 cm; repair recommended.",
    ),
    (
        "left_front_fender",
        "Front Left Fender",
        29,
        29,
        "repaired",
        "Cosmetic panel repaint reported by seller.",
    ),
    ("rear_bumper", "Rear Bumper", 50, 87, "minor", "Small scuff near the loading edge."),
]


def demo_reports(car_id):
    # Stable sampling independent of RNG consumption and brand/photo assignments.
    if car_id.int % 5 >= 2:
        return []
    result = []
    for i in range(1 + (car_id.int % 3 == 0)):
        zone, label, x, y, severity, note = SAMPLES[(car_id.int + i) % len(SAMPLES)]
        result.append(
            dict(
                id=f"demo-{car_id.hex[:12]}-{i}",
                zone=zone,
                label=label,
                x=x,
                y=y,
                severity=severity,
                note=note,
            )
        )
    return result


async def update():
    count = 0
    async with session_factory()() as session, session.begin():
        models = (await session.scalars(select(CarModel.id))).all()
        ids = [
            uuid.uuid5(uuid.NAMESPACE_URL, f"autometric-demo/car/{model}/{index}")
            for model in models
            for index in range(12)
        ]
        cars = (await session.scalars(select(Car).where(Car.id.in_(ids)).with_for_update())).all()
        for car in cars:
            reports = demo_reports(car.id)
            if not car.damage_reports and reports:
                car.damage_reports = reports
                count += 1
    await invalidate_catalog()
    print(f"Added illustrative inspections to {count} demo cars; existing seller reports preserved.")


if __name__ == "__main__":
    asyncio.run(update())
