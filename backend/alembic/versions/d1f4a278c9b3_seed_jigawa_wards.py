"""seed Jigawa wards and correct LGA spelling

Revision ID: d1f4a278c9b3
Revises: 1690c74f89df
Create Date: 2026-12-22 16:40:00.000000

"""
import json
from datetime import datetime, timezone
from pathlib import Path
import re
from typing import Sequence, Union
import uuid

from alembic import op
import sqlalchemy as sa


revision: str = "d1f4a278c9b3"
down_revision: Union[str, None] = "1690c74f89df"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _normalize(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.casefold())


def _ward_id(lga_code: str, ward_name: str) -> uuid.UUID:
    return uuid.uuid5(uuid.NAMESPACE_DNS, f"jigawa-ward-{lga_code}-{ward_name.casefold()}")


def _normalize_sqlite_lga_ids(connection: sa.Connection) -> None:
    if connection.dialect.name != "sqlite":
        return

    lga_ids = connection.execute(sa.text("SELECT id FROM local_government_areas")).scalars().all()
    inspector = sa.inspect(connection)
    referenced_columns = [
        (table_name, foreign_key["constrained_columns"][0])
        for table_name in inspector.get_table_names()
        for foreign_key in inspector.get_foreign_keys(table_name)
        if foreign_key["referred_table"] == "local_government_areas"
        and foreign_key["constrained_columns"]
    ]
    connection.exec_driver_sql("PRAGMA defer_foreign_keys=ON")

    for stored_id in lga_ids:
        normalized_id = uuid.UUID(str(stored_id)).hex
        if normalized_id == stored_id:
            continue
        for table_name, column_name in referenced_columns:
            child = sa.table(table_name, sa.column(column_name, sa.String()))
            connection.execute(
                sa.update(child)
                .where(child.c[column_name] == stored_id)
                .values({column_name: normalized_id})
            )
        connection.execute(
            sa.text("UPDATE local_government_areas SET id=:normalized_id WHERE id=:stored_id"),
            {"normalized_id": normalized_id, "stored_id": stored_id},
        )


def upgrade() -> None:
    connection = op.get_bind()
    _normalize_sqlite_lga_ids(connection)
    lgas = sa.table(
        "local_government_areas",
        sa.column("id", sa.Uuid()),
        sa.column("name", sa.String()),
        sa.column("code", sa.String()),
    )
    wards = sa.table(
        "wards",
        sa.column("id", sa.Uuid()),
        sa.column("lga_id", sa.Uuid()),
        sa.column("name", sa.String()),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    )

    connection.execute(
        sa.update(lgas)
        .where(lgas.c.code == "JG-03", lgas.c.name == "Birini Kudu")
        .values(name="Birnin Kudu")
    )
    lga_rows = connection.execute(sa.select(lgas.c.id, lgas.c.name, lgas.c.code)).all()
    lga_by_name = {
        _normalize(row.name): (uuid.UUID(str(row.id)), row.code)
        for row in lga_rows
    }

    seed_path = Path(__file__).resolve().parents[2] / "app" / "data" / "jigawa_wards.json"
    with seed_path.open(encoding="utf-8") as seed_file:
        seed_data = json.load(seed_file)["local_government_areas"]

    if len(seed_data) != 27 or len(lga_by_name) < len(seed_data):
        raise RuntimeError("The Jigawa LGA seed data does not match the database.")

    existing = {
        (row.lga_id, row.name)
        for row in connection.execute(sa.select(wards.c.lga_id, wards.c.name))
    }
    now = datetime.now(timezone.utc)
    rows = []
    for lga_name, ward_names in seed_data.items():
        lga = lga_by_name.get(_normalize(lga_name))
        if lga is None:
            raise RuntimeError(f"Local Government Area missing from database: {lga_name}")
        lga_id, lga_code = lga
        for ward_name in ward_names:
            if (lga_id, ward_name) in existing:
                continue
            rows.append(
                {
                    "id": _ward_id(lga_code, ward_name),
                    "lga_id": lga_id,
                    "name": ward_name,
                    "created_at": now,
                    "updated_at": now,
                }
            )

    if rows:
        op.bulk_insert(wards, rows)


def downgrade() -> None:
    connection = op.get_bind()
    lgas = sa.table(
        "local_government_areas",
        sa.column("id", sa.Uuid()),
        sa.column("name", sa.String()),
        sa.column("code", sa.String()),
    )
    wards = sa.table("wards", sa.column("id", sa.Uuid()))
    lga_by_name = {
        _normalize(row.name): (row.id, row.code)
        for row in connection.execute(sa.select(lgas.c.id, lgas.c.name, lgas.c.code))
    }

    seed_path = Path(__file__).resolve().parents[2] / "app" / "data" / "jigawa_wards.json"
    with seed_path.open(encoding="utf-8") as seed_file:
        seed_data = json.load(seed_file)["local_government_areas"]

    seeded_ids = [
        _ward_id(lga_by_name[_normalize(lga_name)][1], ward_name)
        for lga_name, ward_names in seed_data.items()
        for ward_name in ward_names
    ]
    if seeded_ids:
        connection.execute(sa.delete(wards).where(wards.c.id.in_(seeded_ids)))
    connection.execute(
        sa.update(lgas)
        .where(lgas.c.code == "JG-03", lgas.c.name == "Birnin Kudu")
        .values(name="Birini Kudu")
    )
