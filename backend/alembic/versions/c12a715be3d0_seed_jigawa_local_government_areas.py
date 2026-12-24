"""seed jigawa local government areas

Revision ID: c12a715be3d0
Revises: ebeca157e7d7
Create Date: 2026-12-22 14:21:54.741360

"""
from typing import Sequence, Union
import uuid
from datetime import datetime, timezone

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c12a715be3d0'
down_revision: Union[str, None] = 'ebeca157e7d7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    names = [
        "Auyo", "Babura", "Birini Kudu", "Birniwa", "Buji", "Dutse",
        "Gagarawa", "Garki", "Gumel", "Guri", "Gwaram", "Gwiwa",
        "Hadejia", "Jahun", "Kafin Hausa", "Kaugama", "Kazaure",
        "Kiri Kasamma", "Kiyawa", "Maigatari", "Malam Madori",
        "Miga", "Ringim", "Roni", "Sule Tankarkar", "Taura",
        "Yankwashi",
    ]
    rows = [
        {
            "id": uuid.uuid5(uuid.NAMESPACE_DNS, f"jigawa-lga-{name.lower()}"),
            "name": name,
            "code": f"JG-{index + 1:02d}",
            "is_active": True,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        }
        for index, name in enumerate(names)
    ]
    op.bulk_insert(sa.table(
        "local_government_areas",
        sa.column("id", sa.Uuid()),
        sa.column("name", sa.String()),
        sa.column("code", sa.String()),
        sa.column("is_active", sa.Boolean()),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    ), rows)


def downgrade() -> None:
    op.execute(
        "DELETE FROM local_government_areas "
        "WHERE code LIKE 'JG-%'"
    )
