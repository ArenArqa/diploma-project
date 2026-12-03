import copy
import csv
import json

import pytest

from scripts.fetch_car_images import DESTINATION, ROOT, local_name, source_records, validate_photo
from scripts.vehicle_photo_sets import model_photo_sets, reviewed_models


def test_reviewed_dataset_has_exact_models_exclusive_vehicle_sets_and_valid_rasters():
    with (ROOT / "data/demo_baselines.csv").open() as source:
        expected = {(row["brand_slug"], row["model_slug"]) for row in csv.DictReader(source)}
    groups = model_photo_sets()
    assert set(groups) == expected and len(expected) == 12
    assert all(len(sets) == 12 for sets in groups.values())
    all_sets = [group for sets in groups.values() for group in sets]
    assert len({group["id"] for group in all_sets}) == 144
    assert sum(len(group["images"]) for group in all_sets) == 180
    assert any(len(group["images"]) == 1 for group in all_sets)  # Never pad with unrelated angles.
    credits = json.loads((DESTINATION / "credits.json").read_text())
    hashes = set()
    for row, number, photo in source_records():
        name = local_name(row, number)
        digest = validate_photo(DESTINATION / name)
        assert digest not in hashes
        hashes.add(digest)
        assert digest == credits[name]["sha256"] == photo["sha256"]
        assert credits[name]["vehicle_set_id"] == row["set_id"]
        assert photo["verified_color"] == row["color"]
        assert photo["verified_body_type"] == row["body_type"]
        assert credits[name]["author"] == photo["author"]
        assert credits[name]["source"].startswith("https://commons.wikimedia.org/wiki/File:")
        assert photo["license_url"].startswith(
            ("https://creativecommons.org/", "https://commons.wikimedia.org/")
        )
    assert len(hashes) == 180
    assert len({photo["commons_filename"] for _, _, photo in source_records()}) == 180


@pytest.mark.parametrize("fault", ["color", "body", "model", "reused_photo", "unreviewed", "empty"])
def test_registry_rejects_unreviewed_or_mixed_vehicle_membership(tmp_path, fault):
    rows = copy.deepcopy(reviewed_models())
    first = rows[0]["photo_sets"][0]
    if fault == "color":
        first["photos"][0]["verified_color"] = "Pink"
    elif fault == "body":
        first["photos"][0]["verified_body_type"] = "coupe"
    elif fault == "model":
        first["id"] = "toyota/camry/set_01"
    elif fault == "reused_photo":
        first["photos"].append(first["photos"][0])
    elif fault == "unreviewed":
        first["review"]["method"] = "filename_guess"
    else:
        first["photos"] = []
    path = tmp_path / "sources.json"
    path.write_text(json.dumps(rows))
    with pytest.raises(ValueError):
        reviewed_models(path)
