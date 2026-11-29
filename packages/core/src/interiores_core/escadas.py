"""Conta da escada: quantos degraus, espelho, piso, onde fica cada degrau e o furo na laje.

Referencial local da escada (mm): ``u`` no sentido da subida do 1º lance, ``v`` à
esquerda de quem sobe; a origem é o meio da borda do 1º degrau. ``gira="direita"``
espelha ``v``. No caracol a origem é o centro e o 1º degrau começa no ângulo
``direcao``.

Regras de bolso (padrões; as checagens usam os limites do ``regras.toml``):
espelho até 185 mm; piso pela fórmula de Blondel (2 × espelho + piso ≈ 635 mm),
nunca menos de 250 mm; altura livre de 2,10 m embaixo da laje.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from itertools import pairwise

from shapely import LineString, Point, Polygon
from shapely.affinity import rotate, translate
from shapely.geometry.base import BaseGeometry
from shapely.ops import linemerge, unary_union

from interiores_core.modelo import Escada, Laje, Pavimento

ESPELHO_ALVO = 175.0
"""Espelho que a conta procura (mm); nunca passa de ``ESPELHO_MAX``."""
ESPELHO_MAX = 185.0
BLONDEL = 635.0
"""2 × espelho + piso (mm): passo confortável."""
PISO_MIN = 250.0
PISO_MAX = 320.0
ALTURA_LIVRE = 2100.0
"""Altura livre embaixo da laje (mm): onde for menos, a laje é furada."""
LAJE_PADRAO = 120.0
"""Espessura da laje quando o pavimento não tem laje lançada (desnível estimado)."""
FOLGA_U = 100.0
"""Escada em U: espaço entre os dois lances (parede ou vão central)."""
NUCLEO = 100.0
"""Caracol: raio do núcleo (coluna central)."""
ARCO = 6
"""Lados por degrau no desenho do caracol."""
ALTURA_GUARDA_CORPO = 1100.0
"""Guarda-corpo (mm): a NBR 14718 pede ao menos 1,10 m."""
ENCOSTA = 60.0
"""Lado a menos disso (mm) de uma parede encosta nela: não leva guarda-corpo."""


@dataclass(frozen=True)
class Degrau:
    numero: int
    """1 = o primeiro a pisar."""
    poligono: Polygon
    """Projeção na planta (coordenadas do pavimento)."""
    z: float
    """Altura do topo (mm a partir do piso do pavimento)."""
    patamar: bool = False


@dataclass(frozen=True)
class EscadaCalculada:
    desnivel: float
    espelhos: int
    espelho: float
    piso: float
    degraus: list[Degrau]
    caminho: list[tuple[float, float]]
    """Linha de subida (para a seta da planta), do pé à chegada."""
    nucleo: Polygon | None = None
    giro: float | None = None
    """Caracol: quanto a escada gira (graus)."""
    lances: tuple[int, ...] = field(default_factory=tuple)
    """Pisos de cada lance (sem o patamar)."""

    @property
    def blondel(self) -> float:
        return 2 * self.espelho + self.piso

    @property
    def contorno(self) -> Polygon:
        """Tudo que a escada ocupa no piso."""
        partes = [d.poligono for d in self.degraus] + ([self.nucleo] if self.nucleo else [])
        return _juntar(unary_union(partes))


def desnivel(pav: Pavimento, e: Escada) -> float:
    """Altura a vencer: a informada, ou pé-direito + espessura da laje do pavimento."""
    if e.desnivel is not None:
        return float(e.desnivel.valor)
    laje = next((x for x in pav.estrutura if isinstance(x, Laje)), None)
    return float(pav.pe_direito.valor) + (laje.espessura.valor if laje else LAJE_PADRAO)


def espelhos_e_piso(h: float, piso: float | None = None) -> tuple[int, float, float]:
    """Número de espelhos, espelho e piso para vencer ``h`` (piso pela fórmula de Blondel,
    em passos de 5 mm, se não vier pronto)."""
    n = max(2, round(h / ESPELHO_ALVO))
    if h / n > ESPELHO_MAX:
        n += 1
    espelho = h / n
    if piso is None:
        piso = min(PISO_MAX, max(PISO_MIN, round((BLONDEL - 2 * espelho) / 5) * 5))
    return n, espelho, piso


def calcular(pav: Pavimento, e: Escada) -> EscadaCalculada:
    """Degraus, patamar e linha de subida da escada, já no lugar do pavimento."""
    h = desnivel(pav, e)
    n, espelho, piso = espelhos_e_piso(h, float(e.piso.valor) if e.piso else None)
    w = float(e.largura.valor)
    s = 1.0 if e.gira == "esquerda" else -1.0
    pisos = n - 1  # o último espelho chega no piso de cima

    def ret(u0: float, u1: float, v0: float, v1: float) -> Polygon:
        return Polygon([(u0, s * v0), (u1, s * v0), (u1, s * v1), (u0, s * v1)])

    locais: list[tuple[Polygon, bool]] = []
    caminho: list[tuple[float, float]] = []
    nucleo: Polygon | None = None
    giro: float | None = None
    lances: tuple[int, ...]
    if e.forma == "reta" or (e.forma in ("L", "U") and pisos < 3):
        locais = [(ret(i * piso, (i + 1) * piso, -w / 2, w / 2), False) for i in range(pisos)]
        caminho = [(0.0, 0.0), (pisos * piso, 0.0)]
        lances = (pisos,)
    elif e.forma in ("L", "U"):
        # pisos = k1 (1º lance) + patamar + k2 (2º lance)
        k1 = e.degraus_primeiro_lance or (pisos - 1) // 2
        k1 = min(max(1, k1), pisos - 2)
        k2 = pisos - 1 - k1
        a = k1 * piso  # onde começa o patamar
        locais = [(ret(i * piso, (i + 1) * piso, -w / 2, w / 2), False) for i in range(k1)]
        if e.forma == "L":
            locais.append((ret(a, a + w, -w / 2, w / 2), True))
            locais += [
                (ret(a, a + w, w / 2 + j * piso, w / 2 + (j + 1) * piso), False) for j in range(k2)
            ]
            meio = a + w / 2
            caminho = [(0.0, 0.0), (meio, 0.0), (meio, s * (w / 2 + k2 * piso))]
        else:
            v2 = w / 2 + FOLGA_U + w / 2  # eixo do 2º lance
            locais.append((ret(a, a + w, -w / 2, v2 + w / 2), True))
            locais += [
                (ret(a - (j + 1) * piso, a - j * piso, v2 - w / 2, v2 + w / 2), False)
                for j in range(k2)
            ]
            meio = a + w / 2
            caminho = [(0.0, 0.0), (meio, 0.0), (meio, s * v2), (a - k2 * piso, s * v2)]
        lances = (k1, k2)
    else:  # caracol / leque, em volta do centro
        r0, r1 = NUCLEO, NUCLEO + w
        rl = (r0 + r1) / 2  # linha de piso
        passo = piso / rl  # rad por degrau na linha de piso
        giro = math.degrees(passo * pisos)

        def setor(t0: float, t1: float) -> Polygon:
            ts = [t0 + (t1 - t0) * k / ARCO for k in range(ARCO + 1)]
            fora = [(r1 * math.cos(t), s * r1 * math.sin(t)) for t in ts]
            dentro = [(r0 * math.cos(t), s * r0 * math.sin(t)) for t in reversed(ts)]
            return Polygon(fora + dentro)

        locais = [(setor(i * passo, (i + 1) * passo), False) for i in range(pisos)]
        caminho = [
            (rl * math.cos(passo * k / 2), s * rl * math.sin(passo * k / 2))
            for k in range(0, 2 * pisos + 1)
        ]
        nucleo = Polygon(
            [(r0 * math.cos(t), r0 * math.sin(t)) for t in (k * math.pi / 8 for k in range(16))]
        )
        lances = (pisos,)

    def no_lugar(g: Polygon) -> Polygon:
        girado = rotate(g, e.direcao, origin=(0, 0))
        return translate(girado, e.inicio[0], e.inicio[1])

    # o patamar é um piso como os outros (só maior): o i-ésimo fica em (i + 1) espelhos
    degraus = [
        Degrau(i + 1, no_lugar(pol), (i + 1) * espelho, patamar)
        for i, (pol, patamar) in enumerate(locais)
    ]
    rad = math.radians(e.direcao)
    c, sn = math.cos(rad), math.sin(rad)
    caminho_global = [
        (e.inicio[0] + u * c - v * sn, e.inicio[1] + u * sn + v * c) for u, v in caminho
    ]
    return EscadaCalculada(
        desnivel=h,
        espelhos=n,
        espelho=espelho,
        piso=piso,
        degraus=degraus,
        caminho=caminho_global,
        nucleo=no_lugar(nucleo) if nucleo is not None else None,
        giro=giro,
        lances=lances,
    )


def furo(pav: Pavimento, e: Escada) -> Polygon | None:
    """Furo na laje do pavimento: em cima dos degraus onde a cabeça bateria (menos de
    ``ALTURA_LIVRE`` do degrau até o fundo da laje), até a chegada."""
    calc = calcular(pav, e)
    fundo = float(pav.pe_direito.valor)
    altos = [d.poligono for d in calc.degraus if fundo - d.z < ALTURA_LIVRE]
    if calc.nucleo is not None and altos:
        altos.append(calc.nucleo)
    if not altos:
        return None
    # fecha frestas estreitas (o vão entre os lances da U): ninguém deixa tira de laje ali
    juntos = unary_union(altos).buffer(FOLGA_U, join_style="mitre")
    return _juntar(juntos.buffer(-FOLGA_U, join_style="mitre"))


@dataclass(frozen=True)
class TrechoGuardaCorpo:
    linha: LineString
    """Na planta (coordenadas do pavimento)."""
    z: float
    """Base (mm do piso do pavimento): 0 em volta do vão."""


@dataclass(frozen=True)
class PontoPerfil:
    """Um ponto do guarda-corpo ao longo do lado da escada."""

    x: float
    y: float
    piso: float
    """Topo do degrau embaixo (mm): o vidro nasce aqui (acompanha os degraus)."""
    linha: float
    """Linha dos bocéis (mm): sobe sem degrau de um bocel ao seguinte; o corrimão fica
    ``ALTURA_GUARDA_CORPO`` acima dela."""


def _linhas(g: BaseGeometry) -> list[LineString]:
    if g.is_empty:
        return []
    soltas = [x for x in getattr(g, "geoms", [g]) if isinstance(x, LineString)]
    junto = linemerge(soltas) if len(soltas) > 1 else (soltas[0] if soltas else g)
    partes = [junto] if isinstance(junto, LineString) else list(getattr(junto, "geoms", []))
    return [p for p in partes if isinstance(p, LineString) and p.length > 50]


def _lado_perto(poligono: Polygon, ponto: tuple[float, float]) -> LineString:
    """O lado do polígono mais perto do ponto (a borda do 1º degrau, a da chegada)."""
    cs = list(poligono.exterior.coords)
    lados = [LineString([cs[i], cs[i + 1]]) for i in range(len(cs) - 1)]
    return min(lados, key=lambda s: s.distance(Point(ponto)))


def _entradas(calc: EscadaCalculada) -> BaseGeometry:
    """Por onde se entra e sai da escada: a frente do 1º degrau e a borda da chegada."""
    primeiro, ultimo = calc.degraus[0].poligono, calc.degraus[-1].poligono
    return unary_union(
        [
            _lado_perto(primeiro, calc.caminho[0]).buffer(5),
            _lado_perto(ultimo, calc.caminho[-1]).buffer(5),
        ]
    )


def _livre(calc: EscadaCalculada, paredes: BaseGeometry) -> BaseGeometry:
    return calc.contorno.exterior.difference(
        unary_union([paredes.buffer(ENCOSTA), _entradas(calc)])
    )


def linhas_guarda_corpo(pav: Pavimento, e: Escada, paredes: BaseGeometry) -> list[LineString]:
    """O guarda-corpo da escada na planta, em linhas corridas."""
    return _linhas(_livre(calcular(pav, e), paredes)) if e.guarda_corpo else []


def perfil_guarda_corpo(
    pav: Pavimento, e: Escada, paredes: BaseGeometry
) -> list[list[PontoPerfil]]:
    """Guarda-corpo da escada em perfil, um por lado aberto (o mesmo de
    :func:`linhas_guarda_corpo`).

    Em cada degrau, a linha dos bocéis vai do topo dele (na borda com o de baixo) ao topo do
    seguinte (na borda com ele), proporcional à distância das duas bordas; no patamar, sobe um
    espelho de ponta a ponta. Onde muda de degrau o perfil repete o ponto com o piso novo
    (o vidro sobe em degrau; o corrimão segue liso).
    """
    if not e.guarda_corpo:
        return []
    calc = calcular(pav, e)
    ds = calc.degraus
    antes: list[BaseGeometry] = [_lado_perto(ds[0].poligono, calc.caminho[0])]
    antes += [d.poligono for d in ds[:-1]]
    depois: list[BaseGeometry] = [d.poligono for d in ds[1:]]
    depois.append(_lado_perto(ds[-1].poligono, calc.caminho[-1]))

    def degrau_em(p: Point) -> int:
        return min(range(len(ds)), key=lambda i: ds[i].poligono.distance(p))

    def linha_em(p: Point, i: int) -> float:
        a, b = antes[i].distance(p), depois[i].distance(p)
        return ds[i].z + (a / (a + b) if a + b > 0 else 0.0) * calc.espelho

    cantos = [Point(c) for d in ds for c in d.poligono.exterior.coords]
    perfis: list[list[PontoPerfil]] = []
    for linha in _linhas(_livre(calc, paredes)):
        # pontos da linha + os cantos de degrau em cima dela (onde muda de degrau), em ordem
        cortes = [Point(c) for c in linha.coords]
        cortes += [c for c in cantos if linha.distance(c) < 2]
        ss = sorted({round(linha.project(c), 1) for c in cortes})
        perfil: list[PontoPerfil] = []
        for s0, s1 in pairwise(ss):
            if s1 - s0 < 1:
                continue
            i = degrau_em(linha.interpolate((s0 + s1) / 2))
            for s in (s0, s1):
                p = linha.interpolate(s)
                ponto = PontoPerfil(p.x, p.y, ds[i].z, linha_em(p, i))
                if not perfil or (perfil[-1].x, perfil[-1].y, perfil[-1].piso) != (
                    ponto.x, ponto.y, ponto.piso
                ):  # fmt: skip
                    perfil.append(ponto)
        if len(perfil) >= 2:
            perfis.append(perfil)
    return perfis


def guarda_corpo_do_vao(
    abaixo: Pavimento, e: Escada, paredes: BaseGeometry
) -> list[TrechoGuardaCorpo]:
    """No andar de cima, em volta do vão da escada que sobe de ``abaixo``: menos onde se
    chega e onde o vão encosta em parede (do andar de cima)."""
    if not e.guarda_corpo or (vao := furo(abaixo, e)) is None:
        return []
    calc = calcular(abaixo, e)
    chegada = _lado_perto(calc.degraus[-1].poligono, calc.caminho[-1]).buffer(5)
    livre = vao.exterior.difference(unary_union([paredes.buffer(ENCOSTA), chegada]))
    return [TrechoGuardaCorpo(linha, 0.0) for linha in _linhas(livre)]


def _juntar(g: BaseGeometry) -> Polygon:
    """Um polígono só (degraus encostados viram uma peça; o maior pedaço, se separados)."""
    g = g.buffer(1, join_style="mitre").buffer(-1, join_style="mitre")
    if isinstance(g, Polygon):
        return g
    partes = [p for p in getattr(g, "geoms", []) if isinstance(p, Polygon)]
    return max(partes, key=lambda p: p.area)
