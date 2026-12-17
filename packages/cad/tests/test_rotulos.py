"""Os textos dos desenhos não caem um em cima do outro nem saem do carimbo."""

import itertools
from pathlib import Path

import pytest
from ezdxf.document import Drawing
from shapely import box

from interiores_cad import rotulos
from interiores_cad.folha import LARGURA_PAINEL, MARGEM
from interiores_cad.planta import Desenho, desenhar_planta
from interiores_cad.vistas import desenhar_vistas
from interiores_core.carregar import ProjetoCarregado, carregar


@pytest.fixture(scope="module")
def casa() -> ProjetoCarregado:
    """A casa mais cheia: móveis encostados, empilhados e lavanderia apertada."""
    return carregar(Path(__file__).resolve().parents[3] / "projetos" / "casa-varanda")


def _textos(doc: Drawing) -> list[tuple[str, float, rotulos.Caixa]]:
    """Texto, x de início e a caixa dele sem a folga."""
    saida = []
    for t in doc.modelspace().query("TEXT"):
        alinhar, p, _ = t.get_placement()
        c = rotulos.caixa(t.dxf.text, (p.x, p.y), t.dxf.height, t.dxf.rotation, alinhar)
        f = t.dxf.height * 0.15 + 0.01
        saida.append((t.dxf.text, p.x, (c[0] + f, c[1] + f, c[2] - f, c[3] - f)))
    return saida


def _painel(d: Desenho) -> tuple[float, float]:
    direita = d.folha.formato.largura - MARGEM
    y = d.folha.origem[1]
    return d.folha.modelo(direita - LARGURA_PAINEL, y)[0], d.folha.modelo(direita, y)[0]


def test_nenhum_texto_em_cima_de_outro(casa: ProjetoCarregado) -> None:
    desenhos = [desenhar_planta(casa, p.id) for p in casa.projeto.pavimentos]
    for p in casa.projeto.pavimentos:
        for c in p.comodos:
            desenhos.append(desenhar_planta(casa, p.id, c.id))
            desenhos += [d for _, d in desenhar_vistas(casa, p.id, c.id)]
    for d in desenhos:
        x0, x1 = _painel(d)
        textos = _textos(d.doc)
        no_desenho = [(t, box(*c)) for t, x, c in textos if x < x0]
        juntos = [
            (a[0], b[0]) for a, b in itertools.combinations(no_desenho, 2) if a[1].intersects(b[1])
        ]
        assert not juntos, (d.titulo, juntos)
        assert all(c[2] <= x1 for _, x, c in textos if x >= x0), d.titulo  # nada sai da folha


def test_movel_sem_lugar_vira_marca_explicada_no_painel(casa: ProjetoCarregado) -> None:
    d = desenhar_planta(casa, "superior", "varanda")
    textos = [t for t, _, _ in _textos(d.doc)]
    assert "m1" in textos
    assert any(t.startswith("m1 ") for t in textos)
    # toda cadeira aparece: com o nome nela ou na lista de marcas
    cadeiras = [m for m in casa.dados_comodos["varanda"].moveis if m.tipo == "cadeira"]
    assert " ".join(textos).count("Cadeira") - sum("'Cadeira'" in t for t in textos) == len(
        cadeiras
    )


def test_titulo_comprido_vai_em_duas_linhas(casa: ProjetoCarregado) -> None:
    d = next(d for v, d in desenhar_vistas(casa, "superior", "varanda") if "varanda-esq" in v.nome)
    textos = [t for t, _, _ in _textos(d.doc)]
    assert {"Elevação da parede ext-varanda-esq", "Varanda / Área gourmet"} <= set(textos)


def test_nome_procura_lugar_dentro_do_movel() -> None:
    lugares = rotulos.Lugares()
    movel = box(0, 0, 100, 40)
    primeiro = lugares.dentro(movel, "Mesa", [], 10, 1)
    assert primeiro is not None and primeiro[0].ponto == (50, 20)
    lugares.reservar(rotulos.caixa("Mesa", (50, 20), 10))
    segundo = lugares.dentro(movel, "Mesa", [], 10, 1)
    assert segundo is not None and segundo[0].ponto != (50, 20)
    assert lugares.dentro(box(0, 0, 5, 5), "Mesa", [], 10, 1) is None
    em_pe = lugares.dentro(box(200, 0, 215, 100), "Balcão", [], 10, 1)
    assert em_pe is not None and em_pe[0].rotacao == 90
