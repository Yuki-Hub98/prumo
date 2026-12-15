"""Peças da lavanderia: catálogo, conjuntos pela largura, símbolo e cestos no nicho."""

import itertools

import pytest

from interiores_core import catalogo, lavanderia, tela
from interiores_core.modelo import Movel
from interiores_core.partes import partes_do_movel
from interiores_core.regras.gerais import _cabe_dentro


def _m(tipo: str, modelo: str | None = None, **extra: object) -> Movel:
    return Movel.model_validate(catalogo.novo_movel(tipo, "x", (1000, 1000), modelo) | extra)


def test_secadora_empilhada_comeca_no_topo_da_maquina() -> None:
    maquina, secadora = _m("maquina_lavar", "frontal"), _m("secadora", "empilhada")
    assert secadora.elevacao is not None
    assert secadora.elevacao.valor == maquina.altura.valor


def test_tres_cestos_dentro_da_largura() -> None:
    m = _m("cestos", "roupa")
    faixas = lavanderia.cestos(m)
    assert len(faixas) == 3
    assert faixas[0][0] >= -m.largura.valor / 2 and faixas[-1][1] <= m.largura.valor / 2
    assert all(a[1] < b[0] for a, b in itertools.pairwise(faixas))


def test_organizador_tem_toalhas_e_cesto_nao() -> None:
    assert partes_do_movel(_m("cestos", "organizadores")) == ("toalhas",)
    assert partes_do_movel(_m("cestos", "roupa")) == ()


@pytest.mark.parametrize("tipo", ["cestos", "varao"])
def test_simbolo_na_planta_e_na_tela(tipo: str) -> None:
    m = _m(tipo)
    linhas = lavanderia.linhas_planta(m)
    assert linhas and len(tela._detalhes_simbolo(m)) == len(linhas)


def test_cestos_cabem_no_nicho_da_bancada_mas_nao_num_movel_comum() -> None:
    cestos, pia = _m("cestos", "roupa"), _m("pia", "180")
    assert not _cabe_dentro(pia, cestos)
    medida = {"valor": 40, "origem": "estimada", "obs": "teste"}
    tampo = {"material": "Granito", "espessura": medida}
    bancada = _m("bancada", None, bancada={"tampo": tampo, "modulos": []})
    largo = bancada.model_copy(update={"largura": pia.largura, "profundidade": pia.profundidade})
    assert _cabe_dentro(largo, cestos)
    assert not _cabe_dentro(largo, _m("tanque"))
