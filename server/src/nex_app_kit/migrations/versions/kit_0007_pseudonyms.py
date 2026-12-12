"""The table of marks — protected values replaced before a question goes to AI (DEV-707).

10.12.2026 the Director: „Pri anonymizácii všetky takto chránené údaje sú len na jednom mieste (v jednej tabuľke)
formou unikátneho ID a samotný text.“ Claude reads ``[OSOBA-0012]``; the value stays here.

Revision ID: kit_0007
Revises: kit_0006
"""

import sqlalchemy as sa
from alembic import op

revision = "kit_0007"
down_revision = "kit_0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "kit_pseudonyms",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("key", sa.Text(), nullable=False),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_kit_pseudonyms"),
        sa.UniqueConstraint("kind", "key", name="uq_kit_pseudonyms_kind_key"),
    )


def downgrade() -> None:
    op.drop_table("kit_pseudonyms")
