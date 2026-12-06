"""The person's colour theme, kept with their layout (DEV-642).

06.12.2026: beside light and dark, each person chooses a colour theme — „Základná“ (the colours as they were) or „Živá“
— in the top bar and in Moje konto. Empty = „Základná“.

Revision ID: kit_0006
Revises: kit_0005
"""

import sqlalchemy as sa
from alembic import op

revision = "kit_0006"
down_revision = "kit_0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("kit_user_layouts", sa.Column("theme", sa.String(32), nullable=True))


def downgrade() -> None:
    op.drop_column("kit_user_layouts", "theme")
