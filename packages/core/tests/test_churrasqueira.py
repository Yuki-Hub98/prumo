"""Churrasqueira de alvenaria: catálogo, partes e símbolo da planta."""

from interiores_core import catalogo, churrasqueira, tela
from interiores_core.modelo import Movel
from interiores_core.partes import partes_do_movel


def _churrasqueira(modelo: str | None = None, **medidas: int) -> Movel:
    dados = catalogo.novo_movel("churrasqueira", "ch", (1000, 1000), modelo)
    for k, v in medidas.items():
        dados[k]["valor"] = v
    return Movel.model_validate(dados)


def test_no_catalogo_com_partes_proprias() -> None:
    m = _churrasqueira()
    assert (m.largura.valor, m.profundidade.valor, m.altura.valor) == (1000, 650, 2600)
    assert partes_do_movel(m) == ("tampo", "grelha", "coifa")


def test_alturas_em_ordem_e_encolhem_se_baixa() -> None:
    md = churrasqueira.medidas(_churrasqueira())
    assert 0 < md.bancada < md.grelha < md.viga < md.coifa < md.chamine < md.topo
    assert md.bancada == churrasqueira.BANCADA
    baixa = churrasqueira.medidas(_churrasqueira(altura=1300))
    assert baixa.chamine < baixa.topo == 1300 and baixa.bancada < churrasqueira.BANCADA


def test_chamine_e_boca_dentro_do_movel() -> None:
    for modelo in ("alvenaria_80", "alvenaria_100", "alvenaria_120"):
        md = churrasqueira.medidas(_churrasqueira(modelo))
        x0, y0, x1, y1 = md.chamine_ret
        assert -md.w < x0 < x1 < md.w and y0 == -md.d and y1 < md.d
        bx0, _, bx1, by1 = md.boca
        assert -md.w < bx0 < bx1 < md.w and by1 == md.d


def test_simbolo_na_planta_e_na_tela() -> None:
    m = _churrasqueira()
    linhas = churrasqueira.linhas_planta(m)
    assert len(linhas) >= 5
    detalhes = tela._detalhes_churrasqueira(m)
    assert len(detalhes) == len(linhas)
    xs = [x for pl in detalhes for x, _ in pl]
    assert min(xs) >= 500 and max(xs) <= 1500  # no pavimento, em volta do centro
