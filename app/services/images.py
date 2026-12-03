import hashlib
import io
import logging
import warnings
from pathlib import Path
from uuid import uuid4

from fastapi.concurrency import run_in_threadpool
from PIL import Image, UnidentifiedImageError

from app.core.exceptions import DomainError
from app.repositories.inventory import get_car, require_owner
from app.services.cache import invalidate_catalog
from app.services.inventory import car_read
from app.services.transactions import transaction

UPLOAD_DIRECTORY = Path(__file__).resolve().parents[2] / "frontend/uploads/cars"
MAX_IMAGE_BYTES = 5 * 1024 * 1024
FORMATS = {
    ".jpg": ("JPEG", "image/jpeg"),
    ".jpeg": ("JPEG", "image/jpeg"),
    ".png": ("PNG", "image/png"),
    ".webp": ("WEBP", "image/webp"),
}
log = logging.getLogger(__name__)


def validate_image(data, filename, content_type):
    extension = Path(filename or "").suffix.lower()
    expected = FORMATS.get(extension)
    if not expected or content_type != expected[1]:
        raise DomainError(415, "invalid_image_type", "Upload a JPG, JPEG, PNG, or WebP image.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as image:
                if image.format != expected[0] or image.width * image.height > 20_000_000:
                    raise ValueError("Image format mismatch or excessive dimensions")
                image.verify()
            with Image.open(io.BytesIO(data)) as image:
                image.load()
    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ) as exc:
        raise DomainError(422, "invalid_image", "Provide a valid image of at most 20 megapixels.") from exc
    return ".jpg" if extension == ".jpeg" else extension


MAX_CAR_IMAGES = 12


async def upload_car_images(session, actor, car_id, uploads, *, replace=False, primary=False):
    """Validate an entire batch, then atomically publish files and gallery metadata."""
    saved = []
    try:
        async with transaction(session):
            car = await get_car(session, car_id, lock=True)
            require_owner(car, actor)
            if not 1 <= len(uploads) <= MAX_CAR_IMAGES:
                raise DomainError(422, "image_count", "Upload between 1 and 12 images.")
            existing = car.images or ([car.image_url] if car.image_url else [])
            # An upload identifies a new seller-provided vehicle; never retain stock angles.
            retained = [] if replace or car.photo_set_id else existing[1:] if primary else existing
            if len(retained) + len(uploads) > MAX_CAR_IMAGES:
                raise DomainError(
                    422,
                    "gallery_full",
                    "A car can have at most 12 images. Replace the gallery to change the selection.",
                )
            batch, hashes = [], set()
            for upload in uploads:
                data = await upload.read(MAX_IMAGE_BYTES + 1)
                if len(data) > MAX_IMAGE_BYTES:
                    raise DomainError(413, "image_too_large", "Maximum image size is 5 MB per file.")
                extension = await run_in_threadpool(
                    validate_image, data, upload.filename, upload.content_type
                )
                digest = hashlib.sha256(data).hexdigest()
                if digest in hashes:
                    raise DomainError(422, "duplicate_image", "Choose distinct photographs for the gallery.")
                hashes.add(digest)
                batch.append((f"{uuid4().hex}{extension}", data))
            UPLOAD_DIRECTORY.mkdir(parents=True, exist_ok=True)
            for filename, data in batch:
                destination = UPLOAD_DIRECTORY / filename
                saved.append(destination)
                await run_in_threadpool(destination.write_bytes, data)
            urls = [f"/uploads/cars/{filename}" for filename, _ in batch]
            car.images = urls + retained if primary else retained + urls
            car.image_url = car.images[0]
            car.photo_set_id = None
            await session.flush()
            await session.refresh(car, ["updated_at"])
            response = car_read(car, private=True)
    except BaseException:
        for path in saved:
            path.unlink(missing_ok=True)
        raise
    finally:
        for upload in uploads:
            await upload.close()
    # Old files stay available to cached listings and immutable payment receipts.
    await invalidate_catalog()
    return response


async def upload_car_image(session, actor, car_id, upload):
    """Legacy endpoint replaces the cover and retains the remaining gallery."""
    return await upload_car_images(session, actor, car_id, [upload], primary=True)
