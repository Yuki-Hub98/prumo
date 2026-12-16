"""contas e permissões

Revisão: b3d7f1a9c2e6
Anterior: a9d3e7c1f5b4
Criada em: 2026-12-16 21:00:00

Contas, sessões de login, módulos, planos e convidados dos projetos. Projetos, modelos e
preferências ganham dono, vazio até ``interiores conta admin <login>`` criar o primeiro admin.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "b3d7f1a9c2e6"
down_revision: str | None = "a9d3e7c1f5b4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_MODELOS = ("modelo_proprio", "modelo_abertura")


def _pacote(tabela: str, itens: str, comentario: str) -> None:
    op.create_table(
        tabela,
        sa.Column("codigo", sa.String(40), nullable=False),
        sa.Column("nome", sa.String(60), nullable=False),
        sa.Column("descricao", sa.Text(), server_default="", nullable=False),
        sa.Column(itens, postgresql.JSONB(), nullable=False, comment=comentario),
        sa.Column("ordem", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("codigo", name=op.f(f"pk_{tabela}")),
    )


def upgrade() -> None:
    _pacote("modulo", "funcoes", "códigos das funções")
    _pacote("plano", "modulos", "códigos dos módulos")
    op.create_table(
        "usuario",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("login", sa.String(40), nullable=False),
        sa.Column("nome", sa.String(120), nullable=False),
        sa.Column("nivel", sa.String(10), nullable=False, comment="admin | editor | leitor"),
        sa.Column("plano", sa.String(40), nullable=False),
        sa.Column(
            "liberados",
            postgresql.JSONB(),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
            comment="módulos além dos do plano",
        ),
        sa.Column(
            "bloqueados",
            postgresql.JSONB(),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
            comment="módulos tirados desta conta",
        ),
        sa.Column("senha", sa.Text(), nullable=False, comment="scrypt$n$r$p$sal$resumo"),
        sa.Column(
            "trocar_senha",
            sa.Boolean(),
            nullable=False,
            comment="a senha é provisória: só deixa trocar",
        ),
        sa.Column("ativo", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "falhas",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="senhas erradas seguidas",
        ),
        sa.Column("bloqueado_ate", sa.DateTime(timezone=True)),
        sa.Column("ultimo_acesso", sa.DateTime(timezone=True)),
        sa.Column(
            "criado_em", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["plano"], ["plano.codigo"], name=op.f("fk_usuario_plano_plano")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_usuario")),
        sa.UniqueConstraint("login", name=op.f("uq_usuario_login")),
    )
    op.create_table(
        "sessao_login",
        sa.Column("resumo", sa.String(64), nullable=False, comment="sha256 do código"),
        sa.Column("usuario_id", sa.BigInteger(), nullable=False),
        sa.Column("expira_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column("visto_em", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["usuario_id"],
            ["usuario.id"],
            name=op.f("fk_sessao_login_usuario_id_usuario"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("resumo", name=op.f("pk_sessao_login")),
    )
    op.create_index(op.f("ix_sessao_login_usuario_id"), "sessao_login", ["usuario_id"])
    op.create_table(
        "projeto_pessoa",
        sa.Column("projeto_id", sa.BigInteger(), nullable=False),
        sa.Column("usuario_id", sa.BigInteger(), nullable=False),
        sa.Column("pode_editar", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(
            ["projeto_id"],
            ["projeto.id"],
            name=op.f("fk_projeto_pessoa_projeto_id_projeto"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["usuario_id"],
            ["usuario.id"],
            name=op.f("fk_projeto_pessoa_usuario_id_usuario"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("projeto_id", "usuario_id", name=op.f("pk_projeto_pessoa")),
    )
    op.create_index(op.f("ix_projeto_pessoa_usuario_id"), "projeto_pessoa", ["usuario_id"])

    op.add_column(
        "projeto",
        sa.Column(
            "dono_id",
            sa.BigInteger(),
            nullable=True,
            comment="vazio só até existir um admin, que fica com os projetos sem dono",
        ),
    )
    op.create_index(op.f("ix_projeto_dono_id"), "projeto", ["dono_id"])
    op.create_foreign_key(
        op.f("fk_projeto_dono_id_usuario"), "projeto", "usuario", ["dono_id"], ["id"]
    )
    for tabela in _MODELOS:
        op.add_column(tabela, sa.Column("dono_id", sa.BigInteger(), nullable=True))
        op.create_foreign_key(
            op.f(f"fk_{tabela}_dono_id_usuario"),
            tabela,
            "usuario",
            ["dono_id"],
            ["id"],
            ondelete="CASCADE",
        )
        op.drop_constraint(op.f(f"uq_{tabela}_codigo"), tabela)
        op.create_unique_constraint(op.f(f"uq_{tabela}_dono_id"), tabela, ["dono_id", "codigo"])

    op.drop_constraint(op.f("pk_preferencia"), "preferencia")
    op.execute("ALTER TABLE preferencia ADD COLUMN id BIGSERIAL")
    op.create_primary_key(op.f("pk_preferencia"), "preferencia", ["id"])
    op.add_column("preferencia", sa.Column("usuario_id", sa.BigInteger(), nullable=True))
    op.create_foreign_key(
        op.f("fk_preferencia_usuario_id_usuario"),
        "preferencia",
        "usuario",
        ["usuario_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_unique_constraint(
        op.f("uq_preferencia_usuario_id"), "preferencia", ["usuario_id", "chave"]
    )


def downgrade() -> None:
    """Volta ao usuário único. Falha se duas pessoas tiverem modelos com o mesmo código."""
    # das preferências, fica a da conta mais antiga
    op.execute(
        "DELETE FROM preferencia p USING preferencia q WHERE p.chave = q.chave "
        "AND (COALESCE(p.usuario_id, 0), p.id) > (COALESCE(q.usuario_id, 0), q.id)"
    )
    op.drop_constraint(op.f("uq_preferencia_usuario_id"), "preferencia")
    op.drop_column("preferencia", "usuario_id")
    op.drop_column("preferencia", "id")
    op.create_primary_key(op.f("pk_preferencia"), "preferencia", ["chave"])
    for tabela in _MODELOS:
        op.drop_constraint(op.f(f"uq_{tabela}_dono_id"), tabela)
        op.create_unique_constraint(op.f(f"uq_{tabela}_codigo"), tabela, ["codigo"])
        op.drop_column(tabela, "dono_id")
    op.drop_column("projeto", "dono_id")
    for tabela in ("projeto_pessoa", "sessao_login", "usuario", "plano", "modulo"):
        op.drop_table(tabela)
