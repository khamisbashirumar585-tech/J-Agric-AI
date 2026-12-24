"""add lga jurisdiction to users

Revision ID: 1690c74f89df
Revises: c12a715be3d0
Create Date: 2026-12-22 14:49:41.751136

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '1690c74f89df'
down_revision: Union[str, None] = 'c12a715be3d0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(sa.Column("managed_lga_id", sa.Uuid(), nullable=True))
        batch_op.create_index(
            op.f("ix_users_managed_lga_id"),
            ["managed_lga_id"],
            unique=False,
        )
        batch_op.create_foreign_key(
            "fk_users_managed_lga_id",
            "local_government_areas",
            ["managed_lga_id"],
            ["id"],
        )


def downgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_constraint("fk_users_managed_lga_id", type_="foreignkey")
        batch_op.drop_index(op.f("ix_users_managed_lga_id"))
        batch_op.drop_column("managed_lga_id")
