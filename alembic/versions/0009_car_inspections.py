"""Seller-reported vehicle inspection markers."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0009_car_inspections"
down_revision = "0008_verified_vehicle_sets"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "cars",
        sa.Column(
            "damage_reports", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")
        ),
    )
    op.create_check_constraint(
        "damage_reports_array",
        "cars",
        "jsonb_typeof(damage_reports) = 'array' AND jsonb_array_length(damage_reports) <= 30",
    )


def downgrade():
    op.drop_constraint(op.f("ck_cars_damage_reports_array"), "cars", type_="check")
    op.drop_column("cars", "damage_reports")
