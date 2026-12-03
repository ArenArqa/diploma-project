"""Restore only explicitly reviewed Commons vehicle sets; never pad a gallery.

Adding a source requires visual review of model, paint, body, and same-vehicle
identity in data/car_image_sources.json. Search results are never auto-approved.
Existing validated files require no network access.
"""

import hashlib
import io
import json
import time
import urllib.error
import urllib.parse
import urllib.request

from PIL import Image, ImageOps

from scripts.vehicle_photo_sets import ROOT, reviewed_models

DESTINATION = ROOT / "frontend/uploads/cars"
MIN_BYTES = 15 * 1024
USER_AGENT = "AutoMetricDiploma/3.0 (educational offline catalog; Commons attribution retained)"


def source_records():
    return [
        (
            {
                **row,
                "set_id": group["id"],
                "color": group["color"],
                "body_type": group["body_type"],
                "review": group["review"],
            },
            number,
            photo,
        )
        for row in reviewed_models()
        for group in row["photo_sets"]
        for number, photo in enumerate(group["photos"], 1)
    ]


def local_name(row, number):
    return f"{row['set_id']}/{number:02d}.jpg"


def commons_url(filename):
    normalized = filename.replace(" ", "_")
    digest = hashlib.md5(normalized.encode(), usedforsecurity=False).hexdigest()
    quoted = urllib.parse.quote(normalized, safe="")
    return f"https://thumb.wikimedia.org/wikipedia/commons/thumb/{digest[0]}/{digest[:2]}/{quoted}/1280px-{quoted}"


def validate_photo(path):
    if path.stat().st_size <= MIN_BYTES:
        raise ValueError(f"Image must exceed 15 KiB: {path}")
    with Image.open(path) as image:
        if image.format != "JPEG" or image.width < 1200 or image.height < 500:
            raise ValueError(f"Expected a high-resolution landscape JPEG: {path}")
        image.verify()
    with Image.open(path) as image:
        image.load()
    return hashlib.sha256(path.read_bytes()).hexdigest()


def perceptual_hash(path):
    with Image.open(path) as source:
        small = ImageOps.grayscale(source).resize((17, 16), Image.Resampling.LANCZOS)
        pixels = list(small.get_flattened_data())
    result = 0
    for y in range(16):
        for x in range(16):
            result = (result << 1) | (pixels[y * 17 + x] > pixels[y * 17 + x + 1])
    return result


def download(url):
    for attempt in range(3):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=35) as response:
                return response.read(30 * 1024 * 1024 + 1)
        except urllib.error.HTTPError as exc:
            if exc.code != 429 or attempt == 2:
                raise
            # Respect rate limits on this endpoint; never switch hosts to bypass them.
            delay = exc.headers.get("Retry-After", "30")
            if not delay.isdigit() or int(delay) > 60:
                raise RuntimeError("Commons requested a longer pause; resume later") from exc
            time.sleep(max(1, int(delay)))
    raise RuntimeError("Commons rate limit persisted")


def fetch():
    records, credits = source_records(), {}
    for row, number, photo in records:
        name = local_name(row, number)
        target = DESTINATION / name
        if not target.exists():
            raw = download(commons_url(photo["commons_filename"]))
            if len(raw) > 30 * 1024 * 1024:
                raise ValueError("Source exceeds download limit")
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = target.with_suffix(".part")
            try:
                with Image.open(io.BytesIO(raw)) as source:
                    if (
                        source.format not in {"JPEG", "PNG", "MPO"}
                        or source.width * source.height > 60_000_000
                    ):
                        raise ValueError("Invalid source photograph")
                    image = ImageOps.exif_transpose(source).convert("RGB")
                    image.thumbnail((1800, 1800), Image.Resampling.LANCZOS)
                    image.save(temporary, format="JPEG", quality=91)
                validate_photo(temporary)
                # Compression may change bytes, but a reviewed view cannot change visually.
                if (perceptual_hash(temporary) ^ int(photo["perceptual_hash"], 16)).bit_count() > 8:
                    raise ValueError(f"Source changed since visual review: {name}")
                temporary.replace(target)
            finally:
                temporary.unlink(missing_ok=True)
            time.sleep(1)
        digest = validate_photo(target)
        if digest != photo["sha256"]:
            raise ValueError(f"Reviewed photo checksum changed: {name}; restore the committed dataset")
        credits[name] = {
            **photo,
            "source": "https://commons.wikimedia.org/wiki/File:"
            + urllib.parse.quote(photo["commons_filename"].replace(" ", "_")),
            "review": row["review"],
            "brand_slug": row["brand_slug"],
            "model_slug": row["model_slug"],
            "changes": "Resized, EXIF-oriented and converted to JPEG; gallery membership visually reviewed.",
        }
    (DESTINATION / "credits.json").write_text(json.dumps(credits, indent=2, ensure_ascii=False) + "\n")
    print(f"Verified {len(records)} photographs in 144 exclusive reviewed vehicle sets (1–4 views each).")


if __name__ == "__main__":
    fetch()
