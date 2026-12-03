"""Ordered multi-image galleries with a backwards-compatible primary cover."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0007_car_galleries"
down_revision = "0006_checkout_payments"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "cars", sa.Column("images", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb"))
    )
    op.execute("UPDATE cars SET images = jsonb_build_array(image_url) WHERE image_url IS NOT NULL")
    op.create_check_constraint(
        "gallery_array", "cars", "jsonb_typeof(images) = 'array' AND jsonb_array_length(images) <= 12"
    )
    op.create_check_constraint(
        "gallery_strings", "cars", "NOT jsonb_path_exists(images, '$[*] ? (@.type() != \"string\")')"
    )
    op.create_check_constraint(
        "gallery_primary",
        "cars",
        "jsonb_array_length(images) = 0 OR (image_url IS NOT NULL AND image_url = images ->> 0)",
    )


def downgrade():
    for name in ("gallery_primary", "gallery_strings", "gallery_array"):
        op.drop_constraint(op.f("ck_cars_" + name), "cars", type_="check")
    op.drop_column("cars", "images")
