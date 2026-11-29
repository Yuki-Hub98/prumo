"""decoração automática no render

Revisão: ebe192a9ca29
Anterior: bfefd4d3e2b6
Criada em: 2026-11-29
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "ebe192a9ca29"
down_revision: str | None = "bfefd4d3e2b6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "render",
        sa.Column(
            "decorar",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
            comment="cortina, tapete, quadros, planta e abajur só na foto",
        ),
    )


def downgrade() -> None:
    op.drop_column("render", "decorar")
