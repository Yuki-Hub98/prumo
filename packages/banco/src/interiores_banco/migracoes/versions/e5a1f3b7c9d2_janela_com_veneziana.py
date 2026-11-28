"""janela com veneziana

Revisão: e5a1f3b7c9d2
Anterior: 43ba1b6c8c5d
Criada em: 2026-11-28 12:00:00

Porta embutida e pivotante usam a coluna ``folha`` que já existe; ``pivo`` e
``guarnicao`` são medidas (tabela de medidas). Só a veneziana da janela precisa de coluna.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e5a1f3b7c9d2"
down_revision: str | None = "43ba1b6c8c5d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "abertura",
        sa.Column(
            "veneziana", sa.Boolean(), nullable=True, comment="janela: com folhas de veneziana"
        ),
    )


def downgrade() -> None:
    op.drop_column("abertura", "veneziana")
