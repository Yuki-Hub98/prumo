"""O que uma regra recebe: o cômodo já resolvido em geometria, móveis e limites."""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from functools import cached_property

from shapely import LineString, Point, Polygon, box
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from interiores_core import geometria
from interiores_core.modelo import (
    Comodo,
    Movel,
    Pavimento,
    PontoInstalacao,
    Porta,
    TrechoInstalacao,
)
from interiores_core.validacao import Problema, Severidade

Ponto = tuple[float, float]
Lado = tuple[Ponto, Ponto]

ALCANCE = 20_000.0
"""Até onde (mm) uma folga é procurada; maior que qualquer cômodo."""
FOLGA_NUMERICA = 1.0


@dataclass
class Contexto:
    pavimento: Pavimento
    comodo: Comodo
    util: Polygon
    """Área livre do cômodo (sem paredes)."""
    moveis: list[Movel]
    limites: Mapping[str, int]
    problemas: list[Problema] = field(default_factory=list)
    estrutura: dict[str, tuple[str, Polygon]] = field(default_factory=dict)
    """O que ocupa o piso do cômodo sem ser parede: pilares, escadas e o vão da escada que
    sobe do andar de baixo. ``id → (nome para a mensagem, polígono já dentro do cômodo)``."""

    # ---------------------------------------------------------------- geometria

    @cached_property
    def poligonos(self) -> dict[str, Polygon]:
        """Projeção no piso de todos os móveis."""
        return {m.id: geometria.poligono_movel(m) for m in self.moveis}

    @cached_property
    def no_piso(self) -> dict[str, Polygon]:
        """Só os móveis apoiados no piso (os elevados não bloqueiam passagem nem porta)."""
        return {m.id: self.poligonos[m.id] for m in self.moveis if m.ocupa_piso}

    @cached_property
    def fora(self) -> BaseGeometry:
        """Tudo que não é piso livre do cômodo (paredes, outros cômodos, rua)."""
        x0, y0, x1, y1 = self.util.bounds
        return box(x0 - ALCANCE, y0 - ALCANCE, x1 + ALCANCE, y1 + ALCANCE).difference(self.util)

    @cached_property
    def livre(self) -> BaseGeometry:
        """Piso livre: área útil menos a projeção dos móveis."""
        fixos = [p for _, p in self.estrutura.values()]
        return self.util.difference(unary_union([*self.no_piso.values(), *fixos]))

    @cached_property
    def portas(self) -> list[Porta]:
        """Portas nas paredes do cômodo que ligam a ele."""
        ids = set(self.comodo.paredes)
        return [
            a
            for a in self.pavimento.aberturas
            if isinstance(a, Porta) and a.parede in ids and self.comodo.id in (a.de, a.para)
        ]

    def instalacoes(self, tipo: str) -> list[BaseGeometry]:
        """Pontos e trechos de instalação do pavimento desse tipo (água, esgoto, ralo...)."""
        achados: list[BaseGeometry] = []
        for i in self.pavimento.instalacoes:
            if i.tipo != tipo:
                continue
            if isinstance(i, PontoInstalacao):
                achados.append(Point(i.posicao))
            elif isinstance(i, TrechoInstalacao):
                achados.append(LineString(i.caminho))
        return achados

    def obstaculos(self, exceto: str | frozenset[str] | None = None) -> BaseGeometry:
        """Paredes/exterior, pilares/escadas e os móveis apoiados no piso, menos os indicados."""
        fora = {exceto} if isinstance(exceto, str) else exceto or frozenset()
        outros = [p for mid, p in self.no_piso.items() if mid not in fora]
        fixos = [p for _, p in self.estrutura.values()]
        return unary_union([self.fora, *fixos, *outros])

    def folga(
        self, lado: Lado, direcao: Ponto, exceto: str | frozenset[str] | None = None
    ) -> float:
        """Distância livre (mm) à frente de ``lado`` na ``direcao``, em toda a largura do lado.

        Mede numa faixa perpendicular ao lado: é a menor distância até a primeira
        parede ou móvel que entra nessa faixa.
        """
        (ax, ay), (bx, by) = lado
        dx, dy = direcao
        tam = math.hypot(bx - ax, by - ay)
        if tam <= 2 * FOLGA_NUMERICA:
            return ALCANCE
        # encolhe 1 mm nas pontas e afasta 1 mm do lado: contato só de borda
        # (o próprio lado, a parede onde ele encosta) não conta como obstáculo
        ux, uy = (bx - ax) / tam * FOLGA_NUMERICA, (by - ay) / tam * FOLGA_NUMERICA
        ox, oy = dx * FOLGA_NUMERICA, dy * FOLGA_NUMERICA
        faixa = self.faixa(
            ((ax + ux + ox, ay + uy + oy), (bx - ux + ox, by - uy + oy)), direcao, ALCANCE
        )
        bate = faixa.intersection(self.obstaculos(exceto))
        if bate.is_empty or bate.area == 0:
            return ALCANCE
        dist = float(LineString(lado).distance(bate))
        # obstáculo colado ao lado (ou sobreposto): a faixa afastada 1 mm acusa 1 mm
        return 0.0 if dist <= FOLGA_NUMERICA + 1e-6 else dist

    @staticmethod
    def faixa(lado: Lado, direcao: Ponto, profundidade: float) -> Polygon:
        (ax, ay), (bx, by) = lado
        dx, dy = direcao
        return Polygon(
            [
                (ax, ay),
                (bx, by),
                (bx + dx * profundidade, by + dy * profundidade),
                (ax + dx * profundidade, ay + dy * profundidade),
            ]
        )

    # ---------------------------------------------------------------- problemas

    def add(
        self,
        severidade: Severidade,
        codigo: str,
        mensagem: str,
        elemento: str | None = None,
        regiao: BaseGeometry | None = None,
    ) -> None:
        contorno: list[tuple[int, int]] | None = None
        posicao: tuple[int, int] | None = None
        if regiao is not None and not regiao.is_empty:
            alvo = regiao if isinstance(regiao, Polygon) else regiao.convex_hull
            if isinstance(alvo, Polygon):
                contorno = [(round(x), round(y)) for x, y in alvo.exterior.coords]
            c = regiao.centroid
            posicao = (round(c.x), round(c.y))
        self.problemas.append(
            Problema(
                severidade=severidade,
                codigo=codigo,
                mensagem=mensagem,
                pavimento=self.pavimento.id,
                comodo=self.comodo.id,
                elemento=elemento,
                posicao=posicao,
                regiao=contorno,
            )
        )


Regra = Callable[[Contexto], None]
"""Uma checagem: lê o contexto e registra problemas com ``ctx.add``."""


# ---------------------------------------------------------------- lados dos móveis


def lado_local(movel: Movel, qual: str) -> tuple[Lado, Ponto]:
    """Segmento e direção para fora de um lado do móvel no referencial global.

    ``qual``: ``"frente"``, ``"costas"``, ``"esquerda"`` ou ``"direita"`` (esquerda
    e direita de quem olha o móvel de frente estando atrás dele, isto é, -x e +x
    locais).
    """
    w, d = movel.largura.valor / 2, movel.profundidade.valor / 2
    locais: dict[str, tuple[Ponto, Ponto, Ponto]] = {
        "frente": ((w, d), (-w, d), (0, 1)),
        "costas": ((-w, -d), (w, -d), (0, -1)),
        "esquerda": ((-w, d), (-w, -d), (-1, 0)),
        "direita": ((w, -d), (w, d), (1, 0)),
    }
    a, b, (vx, vy) = locais[qual]
    ga, gb = geometria.girar_movel(movel, *a), geometria.girar_movel(movel, *b)
    cx, cy = geometria.girar_movel(movel, 0, 0)
    ox, oy = geometria.girar_movel(movel, vx, vy)
    return (ga, gb), (ox - cx, oy - cy)


def onde_na_planta(direcao: Ponto) -> str:
    """Descrição do lado pela direção na planta (y para cima)."""
    dx, dy = direcao
    if abs(dx) >= abs(dy):
        return "à direita na planta" if dx > 0 else "à esquerda na planta"
    return "acima na planta" if dy > 0 else "abaixo na planta"


def de_tipo(moveis: Iterable[Movel], *tipos: str) -> list[Movel]:
    return [m for m in moveis if m.tipo in tipos]
