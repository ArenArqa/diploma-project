"""Unique reviewed vehicle identities and visible body styles."""

import sqlalchemy as sa

from alembic import op

revision = "0008_verified_vehicle_sets"
down_revision = "0007_car_galleries"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("cars", sa.Column("photo_set_id", sa.String(120), nullable=True))
    op.add_column("cars", sa.Column("body_type", sa.String(20), nullable=True))
    op.create_unique_constraint("uq_cars_photo_set_id", "cars", ["photo_set_id"])
    op.create_check_constraint(
        "body_type",
        "cars",
        "body_type IN ('sedan','hatchback','wagon','suv','coupe','convertible','liftback')",
    )


def downgrade():
    op.drop_constraint(op.f("ck_cars_body_type"), "cars", type_="check")
    op.drop_constraint("uq_cars_photo_set_id", "cars", type_="unique")
    op.drop_column("cars", "body_type")
    op.drop_column("cars", "photo_set_id")
