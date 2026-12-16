"""Primeiro admin, o que era de ninguém passa para ele, e a senha guardada como resumo."""

from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from interiores_banco import arquivos, contas
from interiores_banco import tabelas as t
from interiores_core.contas import FUNCOES

SENHA = "uma-senha-boa"


def test_primeiro_admin_fica_com_o_que_nao_tem_dono(sessao: Session, casa: Path) -> None:
    arquivos.importar(sessao, casa)
    sessao.add(t.Preferencia(chave="unidade", valor="m"))
    sessao.add(t.ModeloProprio(codigo="cama", nome="Cama", tipo="cama", dados={}))
    sessao.flush()
    u = contas.criar_admin(sessao, "Yago", SENHA)
    sessao.expire_all()
    assert (u.login, u.nivel, u.trocar_senha) == ("yago", "admin", False)
    assert contas.acesso(sessao, u, "casa") == "dono"
    assert sessao.scalars(select(t.Preferencia.usuario_id)).all() == [u.id]
    assert sessao.scalars(select(t.ModeloProprio.dono_id)).all() == [u.id]
    assert contas.funcoes(sessao, u) == set(FUNCOES)


def test_senha_nao_fica_no_banco_e_admin_recupera_o_acesso(sessao: Session) -> None:
    u = contas.criar_admin(sessao, "yago", SENHA)
    assert SENHA not in u.senha
    achado = contas.entrar(sessao, "YAGO", SENHA)
    assert achado is not None
    codigo = achado[1]
    assert contas.da_sessao(sessao, codigo) is u
    assert codigo not in sessao.scalars(select(t.SessaoLogin.resumo)).all()
    # perdeu a senha: o mesmo comando troca, e as sessões antigas caem
    assert contas.criar_admin(sessao, "yago", "outra-senha-boa").id == u.id
    assert contas.da_sessao(sessao, codigo) is None
    assert contas.entrar(sessao, "yago", SENHA) is None


def test_sempre_sobra_um_admin(sessao: Session) -> None:
    u = contas.criar_admin(sessao, "yago", SENHA)
    with pytest.raises(ValueError, match="pelo menos um admin"):
        contas.conferir_que_sobra_admin(sessao, u)
    contas.criar(sessao, "bia", "Bia", "admin", "gratis", SENHA)
    contas.conferir_que_sobra_admin(sessao, u)


def test_migracao_de_contas_volta(sessao: Session) -> None:
    from alembic import command

    from interiores_banco.migrar import configuracao

    sessao.add(t.Preferencia(chave="unidade", valor="m"))
    contas.criar_admin(sessao, "yago", SENHA)
    cfg = configuracao()
    cfg.attributes["connection"] = sessao.connection()
    command.downgrade(cfg, "a9d3e7c1f5b4")
    command.upgrade(cfg, "head")
