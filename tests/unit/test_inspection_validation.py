from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.pricing_engine.valuation import estimate_sale
from app.schemas.car import CarCreate, CarUpdate


def pin(**changes):
    return {
        "id": "pin-1",
        "zone": "hood",
        "label": "Hood",
        "x": 50,
        "y": 25,
        "severity": "minor",
        "note": "Small scratch",
        **changes,
    }


@pytest.mark.parametrize(
    "changes",
    [
        {"x": -1},
        {"y": 101},
        {"x": float("nan")},
        {"severity": "severe"},
        {"zone": "unknown"},
        {"note": ""},
        {"note": "x" * 301},
    ],
)
def test_invalid_markers_rejected(changes):
    with pytest.raises(ValidationError):
        CarUpdate(damage_reports=[pin(**changes)])


def test_report_limits_and_canonical_label():
    assert CarUpdate(damage_reports=[pin(label="wrong")]).damage_reports[0].label == "Hood"
    assert CarUpdate(damage_reports=[]).damage_reports == []
    for reports in [[pin(), pin()], [pin(id=str(i)) for i in range(31)], None]:
        with pytest.raises(ValidationError):
            CarUpdate(damage_reports=reports)
    assert "damage_reports" in CarCreate.model_fields


def test_damage_adjustment_deduplicates_zones_and_caps_penalty():
    inputs = dict(
        baseline=Decimal("10000000"), year=2020, mileage_km=50000, condition="good", current_year=2026
    )
    clean = estimate_sale(**inputs)
    minor = estimate_sale(**inputs, damage_reports=[pin()])
    moderate = estimate_sale(**inputs, damage_reports=[pin(severity="moderate")])
    repaired = estimate_sale(**inputs, damage_reports=[pin(severity="repaired")])
    assert (
        clean["recommended_price"]
        > repaired["recommended_price"]
        > minor["recommended_price"]
        > moderate["recommended_price"]
    )
    assert estimate_sale(**inputs, damage_reports=[pin(), pin(id="another")]) == minor
    assert estimate_sale(**inputs, damage_reports=[pin(zone=str(i), severity="moderate") for i in range(20)])[
        "factors"
    ]["damage_multiplier"] == Decimal(".92")
