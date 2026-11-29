"""modelos próprios de porta e janela: aberturas editadas guardadas para reaproveitar

Revisão: f2b8c4d6a1e3
Anterior: e5a1f3b7c9d2
Criada em: 2026-11-28 21:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "f2b8c4d6a1e3"
down_revision: str | None = "e5a1f3b7c9d2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "modelo_abertura",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("codigo", sa.String(length=64), nullable=False),
        sa.Column("nome", sa.String(length=120), nullable=False),
        sa.Column("tipo", sa.String(length=10), nullable=False, comment="porta ou janela"),
        sa.Column(
            "dados",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            comment="a porta/janela sem o lugar (interiores_core.modelos_proprios)",
        ),
        sa.Column(
            "criado_em",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_modelo_abertura")),
        sa.UniqueConstraint("codigo", name=op.f("uq_modelo_abertura_codigo")),
    )


def downgrade() -> None:
    op.drop_table("modelo_abertura")
