"""Arredores do cômodo no render: o que se vê pela porta e pela janela.

Sem isto, a porta aberta dá para um vazio cinza e a janela para um fundo liso. Aqui
entram, só na foto do cômodo:

- os **cômodos vizinhos** ligados por porta: piso, paredes, teto, rodapé, móveis e a luz
  do teto de cada um (cores padrão, sem a variação do cômodo principal);
- o **lado de fora**: chão em volta da casa e, em casa, um muro de divisa; o céu ganha
  degradê no ``bpy_cena.py``.

Tudo isso some na vista de cima (o corte mostra só o cômodo) e não vai para o 3D ao vivo.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from shapely import box
from shapely.ops import unary_union

from interiores_core import geometria
from interiores_core.carregar import ProjetoCarregado
from interiores_core.modelo import Porta

if TYPE_CHECKING:
    from interiores_render.cena import _Cena

SO_NA_PERSPECTIVA = ["superior"]
"""Vistas em que os arredores não aparecem."""
CORES_FORA = {"chao_fora": "#86935E", "muro": "#E4DFD6", "calcada": "#C9C3B8"}
AFASTAMENTO_MURO = 4000
"""Muro de divisa a 4 m das paredes de fora (casa); 1,8 m de altura."""


def _esconder(lista: list[dict[str, Any]], desde: int) -> None:
    for peca in lista[desde:]:
        peca["oculto_em"] = sorted({*peca.get("oculto_em", []), *SO_NA_PERSPECTIVA})


def vizinhos(cena: _Cena, carregado: ProjetoCarregado, longe: bool = False) -> list[dict[str, Any]]:
    """Monta os cômodos ligados por porta ao cômodo da ``cena``; devolve as luzes deles.

    ``longe``: também os vizinhos dos vizinhos (a câmera fica no cômodo ao lado e vê as
    portas dele)."""
    from interiores_render.cena import _Cena  # import aqui: cena importa este módulo

    def ligados(cid: str) -> list[str]:
        lados = [(ab.de, ab.para) for ab in cena.pav.aberturas if isinstance(ab, Porta)]
        outros = [b if a == cid else a for a, b in lados if cid in (a, b)]
        return [o for o in outros if cena.pav.comodo(o) is not None]

    ids = list(dict.fromkeys(ligados(cena.comodo.id)))
    if longe:
        ids = list(dict.fromkeys([*ids, *(o for i in ids for o in ligados(i))]))
    ids = [i for i in ids if i != cena.comodo.id]
    luzes = []
    marcas = (len(cena.prismas), len(cena.caixas), len(cena.malhas))
    for cid in ids:
        comodo = cena.pav.comodo(cid)
        assert comodo is not None
        try:
            viz = _Cena(carregado, cena.pav, comodo, None, no_pavimento=True)
        except ValueError:  # cômodo que não fecha: fica de fora da foto
            continue
        viz.teto_na_foto = True  # a câmera está dentro da casa: vê o teto do cômodo ao lado
        viz.prismas, viz.caixas, viz.malhas = cena.prismas, cena.caixas, cena.malhas
        viz.ocupado, viz.paredes_feitas = cena.ocupado, cena.paredes_feitas
        viz.portas_feitas = cena.portas_feitas  # folhas que só saem uma vez
        # materiais do vizinho com sufixo: não herdam a variação de cor do cômodo principal
        proprios: dict[str, dict[str, Any]] = {}
        viz.materiais = proprios
        viz.piso_teto()
        viz.paredes()
        cena.ocupado = viz.ocupado
        viz.revestimentos_()
        viz.rodape()
        viz.moveis_()
        viz.luminarias()
        luzes.append(viz.luzes()[0])
        renomes = {nome: f"{nome}~{cid}" for nome in proprios}
        for nome, props in proprios.items():
            cena.materiais.setdefault(renomes[nome], props)
        for lista, desde in zip((cena.prismas, cena.caixas, cena.malhas), marcas, strict=True):
            for peca in lista[desde:]:
                if peca["material"] in renomes and not peca.get("_viz_ok"):
                    peca["material"] = renomes[peca["material"]]
                    peca["_viz_ok"] = True
    for lista, desde in zip((cena.prismas, cena.caixas, cena.malhas), marcas, strict=True):
        _esconder(lista, desde)
        for peca in lista[desde:]:
            peca.pop("_viz_ok", None)
    return luzes


def exterior(cena: _Cena, casa: bool) -> None:
    """Chão em volta da casa e, em casa, muro de divisa (some na vista de cima)."""
    corpo = unary_union(
        [geometria.corpo(p) for p in cena.pav.paredes if geometria.comprimento(p) > 0]
    )
    if corpo.is_empty:
        return
    x0, y0, x1, y1 = corpo.bounds
    desde = len(cena.prismas)
    # andar de cima: o chão de fora fica lá embaixo, na cota do terreno
    cota = cena.pav.cota_piso.valor
    terreo = cota < 500
    chao = cena.material("fora-chao", CORES_FORA["chao_fora"], rugosidade=0.95, textura="tecido")
    calcada = cena.material("fora-calcada", CORES_FORA["calcada"], rugosidade=0.9)
    longe = 40000.0
    terreno = box(x0 - longe, y0 - longe, x1 + longe, y1 + longe)
    contorno = box(x0, y0, x1, y1)
    # prisma é só o contorno de fora (sem furo): chão e calçada são placas cheias por baixo
    # da casa (abaixo do piso de dentro) e o muro sai em quatro trechos
    cena.prisma("fora-chao", terreno, -cota - 80, -cota - 40, chao)
    cena.prisma("fora-calcada", contorno.buffer(1000, join_style="mitre"),
                -cota - 60, -cota - 25, calcada)  # fmt: skip
    if casa and terreo:
        muro = cena.material("fora-muro", CORES_FORA["muro"], rugosidade=0.9, textura="pintura")
        a, e = AFASTAMENTO_MURO, 150
        trechos = (
            box(x0 - a - e, y0 - a - e, x1 + a + e, y0 - a),  # frente
            box(x0 - a - e, y1 + a, x1 + a + e, y1 + a + e),  # fundo
            box(x0 - a - e, y0 - a, x0 - a, y1 + a),  # esquerda
            box(x1 + a, y0 - a, x1 + a + e, y1 + a),  # direita
        )
        for i, t in enumerate(trechos):
            cena.prisma(f"fora-muro{i}", t, -40, 1800, muro)
    _esconder(cena.prismas, desde)
