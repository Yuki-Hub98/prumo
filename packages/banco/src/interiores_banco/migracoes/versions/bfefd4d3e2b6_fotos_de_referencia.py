"""fotos de referência dos cômodos

Revisão: bfefd4d3e2b6
Anterior: f2b8c4d6a1e3
Criada em: 2026-11-28 20:46:26
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "bfefd4d3e2b6"
down_revision: str | None = "f2b8c4d6a1e3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "referencia",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("projeto_id", sa.BigInteger(), nullable=False),
        sa.Column("comodo", sa.String(length=64), nullable=False),
        sa.Column(
            "nome", sa.String(length=200), nullable=False, comment="nome do arquivo na pasta"
        ),
        sa.Column(
            "tipo",
            sa.String(length=30),
            nullable=False,
            comment="image/jpeg, image/png, image/webp",
        ),
        sa.Column("tamanho", sa.Integer(), nullable=False, comment="bytes"),
        sa.Column(
            "sha256",
            sa.String(length=64),
            nullable=False,
            comment="a mesma foto não entra duas vezes",
        ),
        sa.Column("dados", sa.LargeBinary(), nullable=False),
        sa.Column(
            "paleta",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            comment="[{cor, fracao}], da que mais aparece",
        ),
        sa.Column(
            "analise",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
            comment="interiores_core.referencias.AnaliseFoto (IA de visão)",
        ),
        sa.Column("analisada_em", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "criado_em", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["projeto_id"],
            ["projeto.id"],
            name=op.f("fk_referencia_projeto_id_projeto"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_referencia")),
        sa.UniqueConstraint("projeto_id", "comodo", "nome", name=op.f("uq_referencia_projeto_id")),
    )


def downgrade() -> None:
    op.drop_table("referencia")
