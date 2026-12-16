import pytest

from interiores_core import contas

MODULOS = {c: m.itens for c, m in contas.MODULOS_PADRAO.items()}


def test_padroes_so_citam_o_que_existe_e_o_premium_tem_tudo() -> None:
    assert {f for itens in MODULOS.values() for f in itens} == set(contas.FUNCOES)
    for p in contas.PLANOS_PADRAO.values():
        assert set(p.itens) <= set(MODULOS)
    assert set(contas.PLANOS_PADRAO["premium"].itens) == set(MODULOS)


def test_funcoes_da_conta() -> None:
    def f(nivel: contas.Nivel, lib: list[str], blo: list[str]) -> set[str]:
        return contas.funcoes_liberadas(nivel, ["essencial"], lib, blo, MODULOS)

    assert "tinta" not in f("editor", [], [])
    assert "tinta" in f("editor", ["acabamentos"], [])
    assert "tinta" not in f("editor", ["acabamentos"], ["acabamentos"])
    assert f("editor", ["sumiu"], ["essencial"]) == set()
    assert f("admin", [], ["essencial"]) == set(contas.FUNCOES)


def test_quem_edita() -> None:
    assert contas.pode_editar("editor", "edicao")
    assert not contas.pode_editar("editor", "leitura")
    assert not contas.pode_editar("leitor", "edicao")


def test_login_e_senha() -> None:
    assert contas.conferir_login(" Yago ") == "yago"
    for ruim in ("a", "com espaço", "-x", "joão"):
        with pytest.raises(ValueError):
            contas.conferir_login(ruim)
    for ruim in ("curta", "Maria.Silva", "x" * 201):
        with pytest.raises(ValueError):
            contas.conferir_senha(ruim, "maria.silva")
    contas.conferir_senha("12345678", "yago")
