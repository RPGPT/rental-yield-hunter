"""remove room, student-residence, coliving, and non-apartment rentals

Revision ID: 0031
Revises: 0030
"""

from typing import Optional, Sequence

from alembic import op
from sqlalchemy import text

from yieldhunter.analysis.rooms import is_casasapo_apartment_type, is_room_listing
from yieldhunter.db.repository.common import chunks

revision: str = "0031"
down_revision: Optional[str] = "0030"
branch_labels: Optional[Sequence[str]] = None
depends_on: Optional[Sequence[str]] = None


def upgrade() -> None:
    conn = op.get_bind()
    rows = conn.execute(
        text(
            """
            SELECT rl.id, rl.source, rl.title, rl.description, rl.url, rl.property_type,
                   rr.raw_json->'agency'->>'name' AS agency
            FROM rental_listings rl
            LEFT JOIN rental_raw_data rr ON rr.listing_id = rl.id
            """
        )
    ).fetchall()

    ids_to_delete = [
        r.id
        for r in rows
        if is_room_listing(
            title=r.title,
            description=r.description,
            url=r.url,
            property_type=r.property_type,
            agency=r.agency,
        )
        or (r.source == "casasapo" and not is_casasapo_apartment_type(r.title, r.url))
    ]

    for batch in chunks(ids_to_delete):
        conn.execute(
            text("DELETE FROM rental_listing_price_history WHERE listing_id = ANY(:ids)"),
            {"ids": batch},
        )
        conn.execute(
            text("DELETE FROM rental_raw_data WHERE listing_id = ANY(:ids)"),
            {"ids": batch},
        )
        conn.execute(
            text("DELETE FROM rental_listings WHERE id = ANY(:ids)"),
            {"ids": batch},
        )


def downgrade() -> None:
    pass
