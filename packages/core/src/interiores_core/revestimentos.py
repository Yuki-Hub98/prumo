"""Pisos, revestimentos de parede e forros: tipos, onde cobrem e quanto comprar.

O modelo (``modelo.Revestimento``, ``RevestimentoParede`` e ``Forro``) guarda a escolha; aqui
ficam os nomes e padrões de cada tipo, os retângulos de parede realmente cobertos (sem portas
e janelas) e a conta de compra: m² com a sobra dos cortes, peças e caixas. A sobra e o m² por
caixa têm padrões típicos e podem ser trocados: a sobra na seção ``[revestimento]`` do
``regras.toml``, a caixa no próprio revestimento (o valor do rótulo).
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from itertools import pairwise
from typing import Literal

from shapely import Polygon
from shapely.geometry.polygon import orient

from interiores_core import geometria
from interiores_core.modelo import (
    Comodo,
    Forro,
    Janela,
    Pavimento,
    Revestimento,
    RevestimentoParede,
)

Ponto = tuple[float, float]
Desenho = Literal["placa", "tabua", "liso"]


@dataclass(frozen=True)
class Tipo:
    """Padrões de um material. ``tamanhos``: comprimento × largura de loja, em mm."""

    nome: str
    desenho: Desenho
    cor: str
    cores: tuple[str, ...]
    tamanhos: tuple[tuple[int, int], ...] = ()
    """O primeiro é o padrão."""
    onde: tuple[Literal["piso", "parede"], ...] = ("piso", "parede")
    acabamento: Literal["polido", "acetinado", "fosco"] = "acetinado"
    assentamento: Literal["reto", "amarrado"] = "reto"
    junta: int = 2
    """Rejunte (ou fresta), em mm, só para o desenho."""
    mancha: float = 0.04
    """Quanto o tom varia de uma peça para a outra."""


_CLAROS = ("#E6E1D8", "#F2F0EC", "#D6D1C8", "#BDB7AC", "#8C8780", "#4A4744")
_MADEIRAS = ("#B0906F", "#CDB08A", "#9A7350", "#6F4E37", "#A79B8B", "#4F3A2B")

TIPOS: dict[str, Tipo] = {
    "porcelanato": Tipo(
        "Porcelanato", "placa", "#E6E1D8", _CLAROS,
        ((600, 600), (1200, 600), (800, 800), (900, 900), (1200, 1200), (1200, 200)),
    ),
    "ceramica": Tipo(
        "Cerâmica", "placa", "#F2F0EC",
        ("#F2F0EC", "#E6E1D8", "#C9D6D3", "#9DB4AB", "#5E7F8C", "#3B3F45"),
        ((450, 450), (600, 300), (330, 330), (200, 200), (200, 100), (150, 75)), junta=3,
    ),
    "pastilha": Tipo(
        "Pastilha", "placa", "#A9C3C9",
        ("#A9C3C9", "#F2F0EC", "#6FA3AE", "#2F5D73", "#8FA68E", "#2E2B29"),
        ((50, 50), (25, 25), (100, 100)), junta=3, mancha=0.1,
    ),
    "pedra": Tipo(
        "Pedra (granito, mármore)", "placa", "#CFC8BC",
        ("#CFC8BC", "#F0EDE8", "#A8A29A", "#6E6A66", "#2E2B29"),
        ((600, 600), (400, 400), (1200, 600)), acabamento="polido", junta=2, mancha=0.06,
    ),
    "tijolinho": Tipo(
        "Tijolinho", "placa", "#A9634A", ("#A9634A", "#C08A6A", "#8C4A38", "#E8E2D8", "#4A4744"),
        ((240, 60), (200, 65)), onde=("parede",), acabamento="fosco", assentamento="amarrado",
        junta=10, mancha=0.14,
    ),
    "cimento": Tipo(
        "Cimento queimado", "liso", "#A3A09B", ("#A3A09B", "#BDBAB4", "#7C7A77", "#5A5856"),
    ),
    "madeira": Tipo(
        "Madeira (taco, assoalho)", "tabua", "#B0906F", _MADEIRAS,
        ((1200, 100), (1200, 200), (2400, 100), (420, 70)), assentamento="amarrado", junta=2,
        mancha=0.1,
    ),
    "laminado": Tipo(
        "Laminado", "tabua", "#B0906F", _MADEIRAS, ((1200, 190), (1340, 200), (1280, 240)),
        onde=("piso",), assentamento="amarrado", junta=2, mancha=0.07,
    ),
    "vinilico": Tipo(
        "Vinílico", "tabua", "#CDB08A", _MADEIRAS, ((1200, 180), (1500, 230), (900, 150)),
        assentamento="amarrado", junta=2, mancha=0.05, acabamento="fosco",
    ),
}  # fmt: skip


@dataclass(frozen=True)
class TipoForro:
    nome: str
    cor: str
    cores: tuple[str, ...]
    rebaixo: int
    regua: int | None = None
    reguas: tuple[int, ...] = ()
    bordas: tuple[str, ...] = ("simples",)


FORROS: dict[str, TipoForro] = {
    "gesso": TipoForro(
        "Gesso / drywall", "#FAFAFA", ("#FAFAFA", "#EFEBE3", "#D9D4CB", "#4A4744"), 150,
        bordas=("simples", "tabica", "sanca"),
    ),
    "madeira": TipoForro("Lambri de madeira", "#B98A5E", _MADEIRAS, 100, 100, (100, 70, 150)),
    "ripado": TipoForro("Ripado de madeira", "#9A7350", _MADEIRAS, 150, 30, (30, 20, 50)),
    "pvc": TipoForro(
        "PVC", "#F7F7F5", ("#F7F7F5", "#EDE6D8", "#CDB08A", "#9A7350"), 100, 200, (200, 100),
    ),
}  # fmt: skip


@dataclass(frozen=True)
class Catalogo:
    """O que a tela oferece."""

    revestimentos: dict[str, Tipo]
    forros: dict[str, TipoForro]


def catalogo() -> Catalogo:
    return Catalogo(TIPOS, FORROS)


SANCA = 450.0
"""Largura da moldura da sanca (mm)."""
TABICA = 20.0
"""Vão de sombra entre o forro e a parede (mm)."""


def cor(r: Revestimento | Forro) -> str:
    if r.cor:
        return r.cor
    return FORROS[r.tipo].cor if isinstance(r, Forro) else TIPOS[r.tipo].cor


def assentamento(r: Revestimento) -> str:
    return r.assentamento or TIPOS[r.tipo].assentamento


def acabamento(r: Revestimento) -> str:
    return r.acabamento or TIPOS[r.tipo].acabamento


def descricao(r: Revestimento | Forro) -> str:
    """``Porcelanato 60 × 120 cm, polido``."""
    if isinstance(r, Forro):
        borda = {"tabica": " com tabica", "sanca": " com sanca", "simples": ""}[r.borda]
        return FORROS[r.tipo].nome + borda
    tamanho = ""
    if r.largura and r.comprimento:
        tamanho = f" {_cm(r.largura.valor)} × {_cm(r.comprimento.valor)} cm"
    return f"{TIPOS[r.tipo].nome}{tamanho}, {acabamento(r)}"


def _cm(mm: int) -> str:
    return f"{mm / 10:g}".replace(".", ",")


# ---------------------------------------------------------------- forro


def altura_forro(pav: Pavimento, c: Comodo) -> float:
    """Do piso à face de baixo do forro (sem forro, o pé-direito)."""
    pe = float((c.pe_direito or pav.pe_direito).valor)
    return max(0.0, pe - c.forro.rebaixo.valor) if c.forro else pe


def area_rebaixada(forro: Forro, util: Polygon) -> Polygon | None:
    """Por onde o forro fica na altura rebaixada (na sanca, só a moldura); ``None`` = sem."""
    if forro.borda != "sanca":
        return util
    miolo = miolo_da_sanca(util)
    return Polygon(util.exterior, [miolo.exterior]) if miolo is not None else util


def miolo_da_sanca(util: Polygon) -> Polygon | None:
    """O meio que fica na altura da laje; ``None`` se o cômodo é estreito demais."""
    miolo = geometria.maior_poligono(util.buffer(-SANCA, join_style="mitre"))
    if miolo is None or miolo.buffer(-150).is_empty:
        return None
    return Polygon(miolo.exterior)


# ---------------------------------------------------------------- paredes revestidas


@dataclass(frozen=True)
class Retangulo:
    """Pedaço coberto, ao longo da face (``s``) e na altura (``z``), em mm."""

    s0: float
    s1: float
    z0: float
    z1: float

    @property
    def area(self) -> float:
        return (self.s1 - self.s0) * (self.z1 - self.z0)


@dataclass(frozen=True)
class Face:
    """Face de parede revestida: de ``p`` a ``q``, com o cômodo à esquerda."""

    parede: str
    revestimento: RevestimentoParede
    p: Ponto
    q: Ponto
    retangulos: tuple[Retangulo, ...]

    @property
    def area_m2(self) -> float:
        return sum(r.area for r in self.retangulos) / 1e6


def da_parede(c: Comodo, parede: str) -> RevestimentoParede | None:
    """O revestimento daquela parede (o próprio dela ou o das "demais")."""
    lista = c.revestimentos or []
    proprio = next((r for r in lista if r.parede == parede), None)
    return proprio or next((r for r in lista if r.parede is None), None)


def faces(pav: Pavimento, c: Comodo) -> list[Face]:
    """Faces revestidas do cômodo, já sem os vãos de portas e janelas."""
    if not c.revestimentos:
        return []
    poligono = geometria.poligono_util(pav, c)
    util = geometria.maior_poligono(poligono) if poligono is not None else None
    if util is None:
        return []
    saida = []
    teto = altura_forro(pav, c)
    anel = [(float(x), float(y)) for x, y in orient(util, 1.0).exterior.coords]
    for p, q in pairwise(anel):
        tam = math.dist(p, q)
        paredes = geometria.paredes_da_face(pav, c, p, q) if tam >= 1 else []
        rev = da_parede(c, paredes[0].id) if paredes else None
        if rev is None:
            continue
        w = paredes[0]
        z0 = float(rev.de.valor) if rev.de else 0.0
        z1 = min(teto, float(rev.ate.valor) if rev.ate else teto)
        if w.altura:
            z1 = min(z1, float(w.altura.valor))
        if z1 <= z0:
            continue
        u, _ = geometria.direcao(w)
        sentido = (q[0] - p[0]) * u[0] + (q[1] - p[1]) * u[1] > 0
        s_p = (p[0] - w.inicio[0]) * u[0] + (p[1] - w.inicio[1]) * u[1]
        vaos = []
        for ab in pav.vaos():  # envidraçamento também tira a parede
            if ab.parede != w.id:
                continue
            a = float(ab.distancia_inicio.valor) - s_p
            b = a + ab.largura.valor
            s0, s1 = (a, b) if sentido else (-b, -a)
            base = float(ab.peitoril.valor) if isinstance(ab, Janela) else 0.0
            vaos.append(Retangulo(max(0.0, s0), min(tam, s1), base, base + ab.altura.valor))
        livres = _recortar(Retangulo(0.0, tam, z0, z1), [v for v in vaos if v.s1 > v.s0])
        if livres:
            saida.append(Face(w.id, rev, p, q, tuple(livres)))
    return saida


def _recortar(todo: Retangulo, vaos: list[Retangulo]) -> list[Retangulo]:
    """``todo`` menos os ``vaos``, em faixas verticais (vizinhas iguais viram uma só)."""
    cortes = sorted({todo.s0, todo.s1, *(v.s0 for v in vaos), *(v.s1 for v in vaos)})
    saida: list[Retangulo] = []
    for a, b in pairwise(cortes):
        if b - a < 1:
            continue
        z = todo.z0
        meio = (a + b) / 2
        for v in sorted((v for v in vaos if v.s0 < meio < v.s1), key=lambda v: v.z0):
            if min(v.z0, todo.z1) - z > 1:
                saida.append(Retangulo(a, b, z, min(v.z0, todo.z1)))
            z = max(z, v.z1)
        if todo.z1 - z > 1:
            saida.append(Retangulo(a, b, z, todo.z1))
    return saida


# ---------------------------------------------------------------- quanto comprar

SOBRA_PADRAO = {"reto": 10, "amarrado": 10, "diagonal": 15, "forro": 10}
"""% a mais para cortes e quebras; trocáveis em ``[revestimento]`` do regras.toml."""
CAIXA_PADRAO = 2.0
"""m² por caixa, aproximado, quando o rótulo não foi informado."""


def sobras(regras: Mapping[str, object] | None) -> dict[str, float]:
    secao = (regras or {}).get("revestimento")
    valores: dict[str, float] = dict(SOBRA_PADRAO)
    if isinstance(secao, Mapping):
        for k, v in secao.items():
            if k in valores and isinstance(v, int | float) and not isinstance(v, bool) and v >= 0:
                valores[k] = float(v)
    return valores


@dataclass(frozen=True)
class Item:
    """Um piso, uma parede revestida ou um forro de um cômodo."""

    comodo: str
    onde: str
    produto: str
    cor: str
    area_m2: float
    sobra: float
    """%."""

    @property
    def comprar_m2(self) -> float:
        return self.area_m2 * (1 + self.sobra / 100)


@dataclass
class Compra:
    """O mesmo produto em todos os lugares do andar, com a conta de peças e caixas."""

    produto: str
    cor: str
    area_m2: float = 0.0
    comprar_m2: float = 0.0
    pecas: int | None = None
    caixa_m2: float | None = None
    caixa_estimada: bool = False
    """Sem o m² do rótulo: a caixa é um palpite (peças que somam perto de 2 m²)."""
    caixas: int | None = None
    onde: list[str] = field(default_factory=list)


@dataclass
class Quantidades:
    itens: list[Item]
    compras: list[Compra]


def _caixa(r: Revestimento) -> tuple[float, bool]:
    if r.caixa_m2:
        return r.caixa_m2, False
    assert r.comprimento is not None and r.largura is not None
    peca = r.comprimento.valor * r.largura.valor / 1e6
    return round(max(1, round(CAIXA_PADRAO / peca)) * peca, 4), True


def quantidades(pav: Pavimento, regras: Mapping[str, object] | None = None) -> Quantidades:
    """Áreas por cômodo e a lista de compra do andar (o mesmo produto soma)."""
    pct = sobras(regras)
    itens: list[Item] = []
    compras: dict[tuple[object, ...], tuple[Compra, Revestimento | None]] = {}

    def somar(c: Comodo, onde: str, r: Revestimento | Forro, area: float) -> None:
        produto, tom = descricao(r), cor(r)
        sobra = pct["forro"] if isinstance(r, Forro) else pct[assentamento(r)]
        item = Item(c.id, onde, produto, tom, area, sobra)
        itens.append(item)
        if isinstance(r, Forro):
            regua = r.regua.valor if r.regua else None
            chave: tuple[object, ...] = (produto, tom, regua)
        else:
            chave = (produto, tom, r.caixa_m2)
        compra, _ = compras.setdefault(
            chave, (Compra(produto, tom), None if isinstance(r, Forro) else r)
        )
        compra.area_m2 += area
        compra.comprar_m2 += item.comprar_m2
        if c.nome not in compra.onde:
            compra.onde.append(c.nome)

    for c in pav.comodos:
        poligono = geometria.poligono_util(pav, c)
        util = geometria.maior_poligono(poligono) if poligono is not None else None
        if util is None:
            continue
        if c.revestimento_piso:
            somar(c, "Piso", c.revestimento_piso, util.area / 1e6)
        por_parede: dict[str, tuple[RevestimentoParede, float]] = {}
        for f in faces(pav, c):
            antes = por_parede.get(f.parede, (f.revestimento, 0.0))[1]
            por_parede[f.parede] = (f.revestimento, antes + f.area_m2)
        for pid, (r, area) in sorted(por_parede.items()):
            somar(c, f"Parede {pid}", r, area)
        if c.forro:
            somar(c, "Forro", c.forro, util.area / 1e6)

    for compra, rev in compras.values():
        if rev is None or rev.comprimento is None or rev.largura is None:
            continue
        peca = rev.comprimento.valor * rev.largura.valor / 1e6
        compra.pecas = math.ceil(compra.comprar_m2 / peca - 1e-9)
        compra.caixa_m2, compra.caixa_estimada = _caixa(rev)
        compra.caixas = math.ceil(compra.comprar_m2 / compra.caixa_m2 - 1e-9)
    return Quantidades(itens, [c for c, _ in compras.values()])
