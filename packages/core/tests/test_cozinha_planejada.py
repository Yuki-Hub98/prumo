"""Peças da cozinha planejada: catálogo, partes, símbolo da planta e pedra do tampo."""

import itertools

import pytest

from interiores_core import catalogo, cozinha_planejada, tela
from interiores_core.acabamentos import PEDRA_PADRAO, PEDRAS, cor_da_pedra
from interiores_core.modelo import Movel
from interiores_core.partes import partes_do_movel


def _m(tipo: str, modelo: str | None = None) -> Movel:
    return Movel.model_validate(catalogo.novo_movel(tipo, "x", (1000, 1000), modelo))


def test_cuba_e_so_cuba_e_torneira_na_altura_da_bancada() -> None:
    cuba = _m("pia", "cuba")
    assert partes_do_movel(cuba) == ("cuba", "torneira")
    assert cuba.elevacao is not None and cuba.elevacao.valor == 900
    assert "bancada" in partes_do_movel(_m("pia", "120"))


def test_ripas_dentro_do_painel_e_ate_as_bordas() -> None:
    m = _m("painel_ripado")
    rs = cozinha_planejada.ripas(m)
    w = m.largura.valor / 2
    assert rs[0][0] == -w and rs[-1][2] == pytest.approx(w)
    assert all(a[2] < b[0] for a, b in itertools.pairwise(rs))


def test_mureta_dentro_do_tampo_do_balcao() -> None:
    m = _m("balcao")
    x0, y0, x1, y1 = cozinha_planejada.mureta(m)
    w, d = m.largura.valor / 2, m.profundidade.valor / 2
    assert -w < x0 < x1 < w and -d < y0 < y1 < d


@pytest.mark.parametrize("tipo", ["coifa", "forno", "balcao", "painel_ripado"])
def test_simbolo_na_planta_e_na_tela(tipo: str) -> None:
    m = _m(tipo)
    linhas = cozinha_planejada.linhas_planta(m)
    assert linhas and len(tela._detalhes_simbolo(m)) == len(linhas)


def test_pedra_pelo_nome_do_material() -> None:
    assert cor_da_pedra("Granito preto São Gabriel") == PEDRAS["pret"]
    assert cor_da_pedra("Granito") == PEDRA_PADRAO
    assert cor_da_pedra("MDF branco") is None


def test_balcao_com_armarios_tem_portas_so_na_largura_da_mureta() -> None:
    assert cozinha_planejada.portas_balcao(_m("balcao", "280")) == []
    m = _m("balcao", "armarios_170")
    portas = cozinha_planejada.portas_balcao(m)
    x0, _, x1, _ = cozinha_planejada.mureta(m)
    assert len(portas) == 4
    assert portas[0][0] == x0 and portas[-1][1] == pytest.approx(x1)
    assert {"portas", "puxadores"} <= set(partes_do_movel(m))
