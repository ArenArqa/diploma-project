"""Reviewed physical-vehicle identities. Membership is explicit, never inferred."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE_MANIFEST = ROOT / "data/car_image_sources.json"
BODY_TYPES = {"sedan", "hatchback", "wagon", "suv", "coupe", "convertible", "liftback"}


def reviewed_models(path=SOURCE_MANIFEST):
    rows = json.loads(path.read_text())
    identities, filenames, hashes, models = set(), set(), set(), set()
    for row in rows:
        key = (row["brand_slug"], row["model_slug"])
        if key in models or not all(re.fullmatch(r"[a-z0-9-]+", part) for part in key):
            raise ValueError("Duplicate or invalid model identity")
        models.add(key)
        if len(row["photo_sets"]) != 12:
            raise ValueError(f"Twelve exclusive vehicle sets required for {key}")
        for group in row["photo_sets"]:
            identity = group["id"]
            if identity in identities or not re.fullmatch(r"/".join(key) + r"/set_[0-9]{2}", identity):
                raise ValueError(f"Duplicate or cross-model vehicle set: {identity}")
            identities.add(identity)
            if (
                not group["color"]
                or group["body_type"] not in BODY_TYPES
                or group["review"]["method"] != "manual_visual_review"
                or not group["review"]["evidence"]
                or not 1 <= len(group["photos"]) <= 4
            ):
                raise ValueError(f"Incomplete vehicle review: {identity}")
            for photo in group["photos"]:
                if (
                    photo["vehicle_set_id"] != identity
                    or photo["verified_color"] != group["color"]
                    or photo["verified_body_type"] != group["body_type"]
                ):
                    raise ValueError(f"Mixed vehicle/color/body in {identity}")
                name, digest = photo["commons_filename"], photo["sha256"]
                if name in filenames or digest in hashes or not re.fullmatch(r"[0-9a-f]{64}", digest):
                    raise ValueError(f"Reused or invalid photograph: {name}")
                filenames.add(name)
                hashes.add(digest)
    if len(models) != 12:
        raise ValueError("Exactly twelve supported models required")
    return rows


def model_photo_sets():
    return {
        (row["brand_slug"], row["model_slug"]): [
            {
                **group,
                "images": [
                    f"/uploads/cars/{group['id']}/{number:02d}.jpg"
                    for number in range(1, len(group["photos"]) + 1)
                ],
            }
            for group in row["photo_sets"]
        ]
        for row in reviewed_models()
    }
