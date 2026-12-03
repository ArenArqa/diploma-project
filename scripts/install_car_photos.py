"""Install reviewed vehicle sets into the persistent uploads volume without deleting uploads."""

import json
import shutil

from scripts.fetch_car_images import ROOT, local_name, source_records, validate_photo

UPLOADS = ROOT / "frontend/uploads/cars"


def install_photos():
    source = ROOT / "bundled-car-photos"
    if source.is_dir():
        for row, number, _ in source_records():
            name = local_name(row, number)
            target = UPLOADS / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / name, target)
        shutil.copyfile(source / "credits.json", UPLOADS / "credits.json")
    credits = json.loads((UPLOADS / "credits.json").read_text())
    hashes = set()
    for row, number, photo in source_records():
        name = local_name(row, number)
        digest = validate_photo(UPLOADS / name)
        if (
            digest != photo["sha256"]
            or digest != credits[name]["sha256"]
            or digest in hashes
            or credits[name]["vehicle_set_id"] != row["set_id"]
        ):
            raise ValueError(f"Vehicle photo integrity failed: {name}")
        hashes.add(digest)
    return len(hashes)


if __name__ == "__main__":
    print(f"Installed and verified {install_photos()} reviewed vehicle photographs.")
