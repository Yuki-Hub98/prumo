"""Enfeites: louça, talheres, livros, vasos e peças de parede, e onde eles se apoiam.

Um enfeite é um ``Movel`` comum (medidas, cor, giro), só que quase sempre elevado: fica sobre
um tampo, dentro de um nicho ou preso na parede. Este módulo diz quais superfícies cada móvel
oferece (:func:`superficies`) e acha um lugar livre nelas (:func:`lugar_livre`).

Referencial do móvel: costas em -y, frente em +y, em mm; ``z`` a partir do piso.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass

from shapely import Polygon, box

from interiores_core import cozinha_planejada, geometria, planejado
from interiores_core.catalogo import Categoria, Simbolo, item_do_tipo
from interiores_core.modelo import Janela, Movel, Pavimento

Linhas = list[list[tuple[float, float]]]

PASSO: dict[str, float] = {"taca": 95.0, "vela": 90.0, "prato_parede": 240.0}
"""Distância entre peças iguais: esticar a largura acrescenta peças."""
COM_TAMPO = {
    Simbolo.MESA, Simbolo.GAVETAS, Simbolo.PORTAS, Simbolo.PRATELEIRAS, Simbolo.BALCAO,
    Simbolo.BANCADA,
}  # fmt: skip
TAMPO_EXTRA = {"sob_medida", "prateleira_parede"}
ALTURA_MAX_TAMPO = 2200
"""mm: acima disto o tampo não serve de apoio para enfeite."""
PASSO_BUSCA = 40
ESPESSURA_ESTANTE = 18.0
NA_BORDA = {"lugar_posto"}
"""Vai para a borda da frente do tampo, onde a pessoa senta, e não para o meio."""
RECUO_BORDA = 20.0
ENCOSTO_PAREDE = 60.0
"""mm: até esta distância da face da parede, a peça conta como pendurada nela."""


def eh_enfeite(m: Movel) -> bool:
    item = item_do_tipo(m.tipo)
    return item is not None and item.categoria is Categoria.ENFEITES


def repeticoes(m: Movel) -> list[tuple[float, float]]:
    """Centro (x) e raio máximo de cada peça igual lado a lado."""
    w, d = float(m.largura.valor), float(m.profundidade.valor)
    passo = PASSO.get(m.tipo)
    n = max(1, round(w / passo)) if passo else 1
    parte = w / n
    folga = 0.0 if n == 1 else 6.0
    raio = parte / 2 - folga
    if m.tipo != "prato_parede":
        raio = min(raio, d / 2)
    return [(-w / 2 + (i + 0.5) * parte, raio) for i in range(n)]


def linhas_planta(m: Movel) -> Linhas:
    """Símbolo na planta (vazio se não for enfeite): círculos da louça, lombadas dos livros."""
    if not eh_enfeite(m):
        return []
    w, d = m.largura.valor / 2, m.profundidade.valor / 2
    if m.tipo in ("taca", "vela", "prato", "vaso_decorativo"):
        return [
            [(cx + r * math.cos(a), r * math.sin(a)) for a in (math.pi * k / 10 for k in range(21))]
            for cx, r in repeticoes(m)
        ]
    if m.tipo == "livros" and m.modelo != "pilha":
        return [[(b, -d), (b, d)] for _, b in livros(m)[:-1]]
    if m.tipo == "talheres":
        return [[(x, -d), (x, d)] for x in (-w * 0.7, 0.0, w * 0.7)]
    return []


def livros(m: Movel) -> list[tuple[float, float]]:
    """Começo e fim (x) de cada livro em pé, com lombadas de larguras variadas."""
    w = m.largura.valor / 2
    ritmo = (34.0, 24.0, 42.0, 28.0, 20.0, 38.0)
    larguras: list[float] = []
    while sum(larguras) < 2 * w - 10:
        larguras.append(ritmo[len(larguras) % len(ritmo)])
    escala = 2 * w / sum(larguras)
    saida, x = [], -w
    for larg in larguras:
        saida.append((x, x + larg * escala))
        x += larg * escala
    return saida


# ---------------------------------------------------------------- apoio


@dataclass(frozen=True)
class Superficie:
    nome: str
    z: float
    """Altura do apoio a partir do piso (mm)."""
    area: Polygon
    """No referencial do móvel."""
    vao: float | None = None
    """Altura livre até a chapa de cima (nicho); ``None`` = livre."""


def superficies(m: Movel) -> list[Superficie]:
    """Onde dá para pôr um enfeite neste móvel: o tampo e os nichos abertos, de cima para
    baixo. Vazio para sofá, cama, TV, eletrodoméstico..."""
    if eh_enfeite(m) and m.tipo != "prateleira_parede":
        return []
    w, d = m.largura.valor / 2, m.profundidade.valor / 2
    base = float(m.elevacao.valor) if m.elevacao else 0.0
    topo = base + m.altura.valor
    if m.tipo == "nicho_iluminado":
        vaos = cozinha_planejada.nichos_iluminados(m)
        f = cozinha_planejada.FORRO_NICHO
        fundo = -d + cozinha_planejada.FUNDO_NICHO + f
        return [
            Superficie(f"nicho {len(vaos) - i}", base + z0 + f, box(x0 + f, fundo, x1 - f, d),
                       z1 - z0 - 2 * f)
            for i, (x0, z0, x1, z1) in reversed(list(enumerate(vaos)))
        ]  # fmt: skip
    item = item_do_tipo(m.tipo)
    saida: list[Superficie] = []
    tampo = (item is not None and item.simbolo in COM_TAMPO) or m.tipo in TAMPO_EXTRA
    if (tampo or m.construcao is not None) and topo <= ALTURA_MAX_TAMPO:
        area = geometria.contorno_local(m)
        saida.append(Superficie("em cima", topo, area))
    if m.construcao is not None:
        saida += _nichos_do_planejado(m, base)
    elif item is not None and item.simbolo is Simbolo.PRATELEIRAS:
        e = ESPESSURA_ESTANTE
        n = max(2, round(m.altura.valor / 350))
        passo = (m.altura.valor - e) / n
        saida += [
            Superficie(f"prateleira {n - i}", base + i * passo + e,
                       box(-w + e, -d + 6, w - e, d), passo - e)
            for i in reversed(range(n))
        ]  # fmt: skip
    return saida


def _nichos_do_planejado(m: Movel, base: float) -> list[Superficie]:
    assert m.construcao is not None
    if m.portas == "correr":
        return []
    try:
        calc = planejado.calcular(m)
    except planejado.ConstrucaoInvalidaError:
        return []
    w, d = m.largura.valor / 2, m.profundidade.valor / 2
    abertos = [
        r
        for r in calc.layout
        if r.tipo == "nicho"
        and r.vao is not None
        and not (m.portas == "abrir" and m.construcao.vaos[r.vao].porta)
    ]
    abertos.sort(key=lambda r: (r.vao or 0, -r.y))
    return [
        Superficie(f"nicho {i}", base + r.y,
                   box(w - r.x - r.largura, -d + 8, w - r.x, d - planejado.RECUO_PRATELEIRA),
                   r.altura)
        for i, r in enumerate(abertos, 1)
    ]  # fmt: skip


def _faixa(m: Movel) -> tuple[float, float]:
    base = float(m.elevacao.valor) if m.elevacao else 0.0
    return base, base + m.altura.valor


def _local(suporte: Movel, p: Polygon) -> Polygon:
    """Polígono do pavimento no referencial do ``suporte``."""
    a = math.radians(-suporte.rotacao)
    c, s = math.cos(a), math.sin(a)
    cx, cy = suporte.centro
    return Polygon(
        [((x - cx) * c - (y - cy) * s, (x - cx) * s + (y - cy) * c) for x, y in p.exterior.coords]
    )


def superficie_de(suporte: Movel, peca: Movel) -> Superficie | None:
    """Superfície do ``suporte`` em que a ``peca`` está apoiada (``None`` se em nenhuma)."""
    if suporte.id == peca.id or not eh_enfeite(peca):
        return None
    z, topo = _faixa(peca)
    pegada = _local(suporte, geometria.poligono_movel(peca))
    for s in superficies(suporte):
        cabe = s.vao is None or topo - z <= s.vao + 1
        if abs(s.z - z) <= 2 and cabe and s.area.buffer(30).contains(pegada.centroid):
            return s
    return None


def lugar_livre(
    suporte: Movel, s: Superficie, peca: Movel, outros: Iterable[Movel]
) -> tuple[int, int]:
    """Centro (no pavimento) do lugar livre mais perto do meio da superfície (ou da borda da
    frente: ``NA_BORDA``), com a peça já girada como o suporte.
    Levanta ``ValueError`` se ela não couber."""
    nome = suporte.nome or suporte.id
    if s.vao is not None and peca.altura.valor > s.vao:
        raise ValueError(
            f"não cabe: a peça tem {peca.altura.valor} mm de altura e o {s.nome} de '{nome}' "
            f"tem {s.vao:.0f} mm livres"
        )
    w, d = peca.largura.valor / 2, peca.profundidade.valor / 2
    x0, y0, x1, y1 = s.area.bounds
    if 2 * w > x1 - x0 + 1 or 2 * d > y1 - y0 + 1:
        raise ValueError(
            f"não cabe: a peça tem {2 * w:.0f} × {2 * d:.0f} mm e '{nome}' ({s.nome}) tem "
            f"{x1 - x0:.0f} × {y1 - y0:.0f} mm"
        )
    z0, z1 = s.z, s.z + peca.altura.valor
    ocupado = [
        _local(suporte, geometria.poligono_movel(o))
        for o in outros
        if o.id not in (suporte.id, peca.id) and _faixa(o)[0] < z1 and _faixa(o)[1] > z0
    ]
    mx, my = s.area.centroid.x, s.area.centroid.y
    if not s.area.contains(s.area.centroid):  # em L: começa pelo trecho das costas
        mx, my = s.area.representative_point().coords[0]
    if peca.tipo in NA_BORDA:
        my = max(y0 + d, y1 - d - RECUO_BORDA)
    area = s.area.buffer(1)
    nx, ny = int((x1 - x0) / PASSO_BUSCA) + 1, int((y1 - y0) / PASSO_BUSCA) + 1
    passos = [(i, j) for i in range(-nx, nx + 1) for j in range(-ny, ny + 1)]
    for i, j in sorted(passos, key=lambda p: (p[0] ** 2 + 4 * p[1] ** 2, -p[0], p[1])):
        x, y = mx + i * PASSO_BUSCA, my + j * PASSO_BUSCA
        pegada = box(x - w, y - d, x + w, y + d)
        if area.contains(pegada) and not any(pegada.intersection(o).area > 1 for o in ocupado):
            gx, gy = geometria.girar_movel(suporte, x, y)
            return round(gx), round(gy)
    raise ValueError(f"não há lugar livre em '{nome}' ({s.nome}) para esta peça")


# ---------------------------------------------------------------- parede


def vao_atras(pav: Pavimento, m: Movel) -> str | None:
    """Id da porta/janela que a peça pendurada tapa (ali não há parede para o prego)."""
    z0, z1 = _faixa(m)
    peca = geometria.poligono_movel(m)
    for ab in pav.vaos():
        parede = pav.parede(ab.parede)
        if parede is None:
            continue
        a0 = ab.peitoril.valor if isinstance(ab, Janela) else 0
        if z1 <= a0 or z0 >= a0 + ab.altura.valor:
            continue
        u, n = geometria.direcao(parede)
        d0, fora = ab.distancia_inicio.valor, parede.espessura.valor / 2 + ENCOSTO_PAREDE
        cantos = [(d0, -fora), (d0 + ab.largura.valor, -fora), (d0 + ab.largura.valor, fora),
                  (d0, fora)]  # fmt: skip
        ret = Polygon(
            [
                (parede.inicio[0] + u[0] * s + n[0] * t, parede.inicio[1] + u[1] * s + n[1] * t)
                for s, t in cantos
            ]
        )
        if ret.intersection(peca).area > 1:
            return ab.id
    return None


def trecho_livre(
    pav: Pavimento, comodo_id: str, parede_id: str, peca: Movel, outros: Iterable[Movel]
) -> int:
    """Distância do início da parede em que a peça fica mais perto do meio dela (no trecho do
    cômodo) sem tapar porta, janela nem outro móvel. ``ValueError`` se não houver lugar."""
    comodo = next((c for c in pav.comodos if c.id == comodo_id), None)
    util = geometria.poligono_util(pav, comodo) if comodo else None
    parede = pav.parede(parede_id)
    if parede is None or util is None:
        raise ValueError(f"a parede '{parede_id}' não delimita o cômodo '{comodo_id}'")
    z0, z1 = _faixa(peca)
    ocupado = [
        geometria.poligono_movel(o)
        for o in outros
        if o.id != peca.id and _faixa(o)[0] < z1 and _faixa(o)[1] > z0
    ]
    larg, prof = peca.largura.valor, peca.profundidade.valor
    area = util.buffer(1)
    dentro: list[int] = []
    livres: list[int] = []
    for dist in range(0, int(geometria.comprimento(parede)) - larg + 1, 10):
        centro, rot = geometria.na_parede(pav, comodo_id, parede_id, dist, larg, prof)
        posta = peca.model_copy(update={"centro": centro, "rotacao": rot})
        pegada = geometria.poligono_movel(posta)
        if not area.contains(pegada):
            continue
        dentro.append(dist)
        if vao_atras(pav, posta) is None and not any(
            pegada.intersection(o).area > 1 for o in ocupado
        ):
            livres.append(dist)
    if not livres:
        raise ValueError(
            f"não há trecho livre na parede '{parede_id}' para uma peça de {larg} mm de largura "
            f"a {z0:.0f} mm do piso"
        )
    meio = (dentro[0] + dentro[-1]) / 2
    return min(livres, key=lambda d: abs(d - meio))
