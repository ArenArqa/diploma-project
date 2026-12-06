from typing import Annotated, Literal

from pydantic import AfterValidator, Field, model_validator

from app.schemas.common import Schema

ZONE_LABELS = {
    "front_bumper": "Front Bumper",
    "hood": "Hood",
    "roof": "Roof",
    "trunk": "Trunk",
    "rear_bumper": "Rear Bumper",
    "left_front_door": "Front Left Door",
    "right_front_door": "Front Right Door",
    "left_rear_door": "Rear Left Door",
    "right_rear_door": "Rear Right Door",
    "left_front_fender": "Front Left Fender",
    "right_front_fender": "Front Right Fender",
    "left_rear_fender": "Rear Left Fender",
    "right_rear_fender": "Rear Right Fender",
    "left_mirror": "Left Mirror",
    "right_mirror": "Right Mirror",
}


class DamageReport(Schema):
    id: str = Field(min_length=1, max_length=80, pattern=r"^[a-zA-Z0-9_-]+$")
    zone: Literal[
        "front_bumper",
        "hood",
        "roof",
        "trunk",
        "rear_bumper",
        "left_front_door",
        "right_front_door",
        "left_rear_door",
        "right_rear_door",
        "left_front_fender",
        "right_front_fender",
        "left_rear_fender",
        "right_rear_fender",
        "left_mirror",
        "right_mirror",
    ]
    label: str = Field(min_length=1, max_length=80)
    x: float = Field(ge=0, le=100, allow_inf_nan=False)
    y: float = Field(ge=0, le=100, allow_inf_nan=False)
    severity: Literal["minor", "moderate", "repaired"]
    note: str = Field(min_length=1, max_length=300)

    @model_validator(mode="after")
    def canonical_label(self):
        self.label = ZONE_LABELS[self.zone]
        return self


def unique_ids(reports):
    if len({report.id for report in reports}) != len(reports):
        raise ValueError("Inspection marker IDs must be unique")
    return reports


DamageReports = Annotated[list[DamageReport], Field(max_length=30), AfterValidator(unique_ids)]
