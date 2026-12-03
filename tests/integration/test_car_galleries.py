import io

import pytest
from PIL import Image
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.main import app
from app.services import images

pytestmark = pytest.mark.integration


def photo(color):
    output = io.BytesIO()
    Image.new("RGB", (120, 80), color).save(output, format="PNG")
    return output.getvalue()


@pytest.fixture
def gallery_store(tmp_path, monkeypatch):
    monkeypatch.setattr(images, "UPLOAD_DIRECTORY", tmp_path)
    mount = next(route for route in app.routes if getattr(route, "name", None) == "car-images")
    monkeypatch.setattr(mount.app, "directory", str(tmp_path))
    monkeypatch.setattr(mount.app, "all_directories", [str(tmp_path)])
    return tmp_path


def batch(*colors):
    return [
        ("files", (f"photo-{index}.png", photo(color), "image/png")) for index, color in enumerate(colors)
    ]


async def test_gallery_upload_append_replace_and_legacy_cover(client, inventory, headers, gallery_store):
    path = f"/api/v1/cars/{inventory.cars[2]}/images"
    await client.get("/api/v1/listings?listing_type=sale")
    first = await client.post(path, headers=headers["user"], files=batch("red", "blue", "green"))
    assert first.status_code == 200, first.text
    images = first.json()["images"]
    assert len(images) == len(set(images)) == 3 and images[0] == first.json()["image_url"]
    for url in images:
        assert (await client.get(url)).status_code == 200
    listing = (await client.get("/api/v1/listings?listing_type=sale")).json()["items"][0]
    assert listing["car"]["images"] == images
    appended = await client.post(path, headers=headers["user"], files=batch("yellow"))
    assert appended.json()["images"][:3] == images and len(appended.json()["images"]) == 4
    legacy = await client.post(
        path.removesuffix("images") + "image",
        headers=headers["user"],
        files={"file": ("cover.png", photo("black"), "image/png")},
    )
    assert legacy.status_code == 200
    assert legacy.json()["images"][1:] == appended.json()["images"][1:]
    replaced = await client.post(
        path, headers=headers["user"], data={"replace": "true"}, files=batch("white", "purple")
    )
    assert len(replaced.json()["images"]) == 2
    # Old cover files are retained for cached cards and receipts.
    assert (await client.get(images[0])).status_code == 200


async def test_gallery_invalid_batch_and_permissions_are_atomic(client, inventory, headers, gallery_store):
    path = f"/api/v1/cars/{inventory.cars[2]}/images"
    assert (await client.post(path, files=batch("red"))).status_code == 401
    assert (await client.post(path, headers=headers["outsider"], files=batch("red"))).status_code == 404
    invalid = batch("red") + [("files", ("bad.png", b"broken", "image/png"))]
    assert (await client.post(path, headers=headers["user"], files=invalid)).status_code == 422
    assert (await client.post(path, headers=headers["user"], files=batch("red", "red"))).status_code == 422
    assert not list(gallery_store.iterdir())
    car = (await client.get(f"/api/v1/cars/{inventory.cars[2]}", headers=headers["user"])).json()
    assert car["images"] == [] and car["image_url"] is None


async def test_gallery_limit_and_failed_transaction_cleanup(
    client, inventory, headers, gallery_store, monkeypatch
):
    path = f"/api/v1/cars/{inventory.cars[2]}/images"
    assert (
        await client.post(path, headers=headers["user"], files=batch(*[f"#{n:06x}" for n in range(13)]))
    ).status_code == 422

    def fail(*args, **kwargs):
        raise RuntimeError("Transaction failure")

    monkeypatch.setattr(images, "car_read", fail)
    with pytest.raises(RuntimeError):
        await client.post(path, headers=headers["user"], files=batch("red", "blue", "green"))
    assert not list(gallery_store.iterdir())


async def test_database_gallery_checks(db, inventory):
    for sql in (
        "images = '{}'::jsonb",
        "images = '[123]'::jsonb",
        "images = '[\"/uploads/cars/a.jpg\"]'::jsonb, image_url = '/uploads/cars/b.jpg'",
    ):
        with pytest.raises(IntegrityError):
            async with db() as session, session.begin():
                await session.execute(
                    text(f"UPDATE cars SET {sql} WHERE id = :id"), {"id": inventory.cars[0]}
                )


@pytest.mark.parametrize("legacy", [False, True])
async def test_upload_detaches_reviewed_stock_set_and_never_mixes_views(
    client, inventory, headers, gallery_store, db, legacy
):
    from app.models import Car
    from scripts.update_car_images import assign_model_photos

    async with db() as session, session.begin():
        await assign_model_photos(session)
        car = await session.get(Car, inventory.cars[2])
        stock = list(car.images)
    path = f"/api/v1/cars/{inventory.cars[2]}"
    blocked = await client.patch(path, headers=headers["user"], json={"color": "Purple"})
    assert blocked.status_code == 409 and blocked.json()["error"]["code"] == "verified_photo_color"
    # Default append must replace the stock set, avoiding a hybrid stock/upload gallery.
    files = {"file": ("own-car.png", photo("purple"), "image/png")} if legacy else batch("purple")
    uploaded = await client.post(
        path + ("/image" if legacy else "/images"), headers=headers["user"], files=files
    )
    assert uploaded.status_code == 200, uploaded.text
    result = uploaded.json()
    assert result["photo_set_id"] is None and len(result["images"]) == 1
    assert not set(stock) & set(result["images"])
    assert (await client.patch(path, headers=headers["user"], json={"color": "Purple"})).status_code == 200


async def test_database_prevents_reusing_reviewed_vehicle_identity(db, inventory):
    from app.models import Car
    from scripts.update_car_images import assign_model_photos

    async with db() as session, session.begin():
        await assign_model_photos(session)
    with pytest.raises(IntegrityError):
        async with db() as session, session.begin():
            first, second = [await session.get(Car, key) for key in inventory.cars[:2]]
            second.photo_set_id = first.photo_set_id
