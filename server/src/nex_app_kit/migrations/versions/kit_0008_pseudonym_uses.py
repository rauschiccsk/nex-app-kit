"""Marks a question forgets — deleted after the question unless another running question uses them (DEV-746).

14.12.2026 NEX Knowledge 1.3.0 (specification §9.1 point 10): the table of marks kept every value for good. A question
that forgets its marks gives them ``kept = false`` and records its uses with a time limit; a mark no question keeps and
none uses is deleted. The marks given until now stay kept.

Revision ID: kit_0008
Revises: kit_0007
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "kit_0008"
down_revision = "kit_0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("kit_pseudonyms", sa.Column("kept", sa.Boolean(), server_default=sa.true(), nullable=False))
    op.create_table(
        "kit_pseudonym_uses",
        sa.Column("question", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "pseudonym_id",
            sa.Integer(),
            sa.ForeignKey(
                "kit_pseudonyms.id", ondelete="CASCADE", name="fk_kit_pseudonym_uses_pseudonym_id_kit_pseudonyms"
            ),
            nullable=False,
        ),
        sa.Column("until", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("question", "pseudonym_id", name="pk_kit_pseudonym_uses"),
    )
    op.create_index("ix_kit_pseudonym_uses_pseudonym_id", "kit_pseudonym_uses", ["pseudonym_id"])


def downgrade() -> None:
    op.drop_index("ix_kit_pseudonym_uses_pseudonym_id", table_name="kit_pseudonym_uses")
    op.drop_table("kit_pseudonym_uses")
    op.drop_column("kit_pseudonyms", "kept")
