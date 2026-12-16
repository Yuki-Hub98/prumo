"""acabamentos do cômodo

Revisão: a9d3e7c1f5b4
Anterior: ebe192a9ca29
Criada em: 2026-12-16 18:00:00

Piso, paredes revestidas e forro escolhidos na tela, numa coluna JSON do cômodo.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "a9d3e7c1f5b4"
down_revision: str | None = "ebe192a9ca29"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "comodo",
        sa.Column(
            "acabamentos",
            postgresql.JSONB(),
            nullable=True,
            comment="piso, paredes revestidas e forro (revestimento_piso, revestimentos, forro)",
        ),
    )


def downgrade() -> None:
    op.drop_column("comodo", "acabamentos")
