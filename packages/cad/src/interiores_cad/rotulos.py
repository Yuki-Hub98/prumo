"""Onde cada texto do desenho cabe, sem cair em cima de outro.

Cada texto escrito reserva o seu lugar; os próximos procuram um livre. Nome de móvel fica
dentro do móvel (mudando de posição, em mais linhas, deitado ou um pouco menor) e, sem
lugar, vira uma marca (``m1``) explicada no painel da folha.
"""

from __future__ import annotations

import math
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from functools import lru_cache

from ezdxf.enums import TextEntityAlignment as Alinhar
from ezdxf.fonts import fonts
from shapely import box, prepare
from shapely.geometry import Polygon

from interiores_cad.estilo import FONTE

Caixa = tuple[float, float, float, float]
"""(xmin, ymin, xmax, ymax) em unidades de modelo."""
Vetor = tuple[float, float]

REDUCOES = (1.0, 0.85, 0.7)
"""Tamanhos tentados para o nome do móvel (1,4 mm de papel é o menor)."""
ENTRELINHA = 1.6
# fração da largura (altura) à esquerda (abaixo) do ponto; fora daqui, metade
_A_ESQUERDA = {
    Alinhar.MIDDLE_LEFT: 0.0, Alinhar.BOTTOM_LEFT: 0.0,
    Alinhar.MIDDLE_RIGHT: 1.0, Alinhar.BOTTOM_RIGHT: 1.0,
}  # fmt: skip
_ABAIXO = {
    Alinhar.BOTTOM_LEFT: 0.0, Alinhar.BOTTOM_CENTER: 0.0, Alinhar.BOTTOM_RIGHT: 0.0,
    Alinhar.TOP_CENTER: 1.0,
}  # fmt: skip


@lru_cache(maxsize=4096)
def _largura_relativa(texto: str) -> float:
    return float(fonts.make_font(FONTE, 100).text_width(texto)) / 100


def largura(texto: str, altura: float) -> float:
    """Largura real do texto na fonte dos desenhos, na unidade de ``altura``."""
    return _largura_relativa(texto) * altura


def caixa(
    texto: str,
    ponto: Vetor,
    altura: float,
    rotacao: float = 0.0,
    alinhamento: Alinhar = Alinhar.MIDDLE_CENTER,
) -> Caixa:
    """Retângulo que o texto ocupa, com uma folga pequena em volta."""
    larg, folga = largura(texto, altura), altura * 0.15
    x0 = -larg * _A_ESQUERDA.get(alinhamento, 0.5)
    y0 = -altura * _ABAIXO.get(alinhamento, 0.5)
    cos, sen = math.cos(math.radians(rotacao)), math.sin(math.radians(rotacao))
    cantos = [
        (ponto[0] + x * cos - y * sen, ponto[1] + x * sen + y * cos)
        for x in (x0 - folga, x0 + larg + folga)
        for y in (y0 - folga, y0 + altura + folga)
    ]
    xs, ys = [c[0] for c in cantos], [c[1] for c in cantos]
    return min(xs), min(ys), max(xs), max(ys)


def _juntar(caixas: Sequence[Caixa]) -> Caixa:
    a, b, c, d = zip(*caixas, strict=True)
    return min(a), min(b), max(c), max(d)


@dataclass(frozen=True)
class Linha:
    texto: str
    ponto: Vetor
    altura: float
    rotacao: float


@dataclass
class Lugares:
    """Os lugares já ocupados por texto no desenho."""

    ocupados: list[Caixa] = field(default_factory=list)

    def reservar(self, *caixas: Caixa) -> None:
        self.ocupados.extend(caixas)

    def livre(self, c: Caixa) -> bool:
        return not any(
            c[0] < o[2] and o[0] < c[2] and c[1] < o[3] and o[1] < c[3] for o in self.ocupados
        )

    def dentro(self, corpo: Polygon, nome: str, resto: Sequence[str], altura: float,
               passo: float) -> list[Linha] | None:  # fmt: skip
        """Linhas do nome (e de ``resto``, menores) num lugar livre dentro do ``corpo``; o mais
        perto do meio. ``None``: não cabe. ``passo``: de quanto em quanto procura."""
        x0, y0, x1, y1 = corpo.bounds
        prepare(corpo)
        pontos = list(_do_meio_para_fora(corpo, passo))
        deitado = (0.0,) if x1 - x0 >= y1 - y0 else (0.0, 90.0)
        for reducao in REDUCOES:
            h = altura * reducao
            for rot in deitado:
                for partes in _quebras(nome):
                    textos = [(t, h) for t in partes] + [(t, h * 0.85) for t in resto]
                    for centro in pontos:
                        linhas = _empilhar(textos, centro, h * ENTRELINHA, rot)
                        c = _juntar([caixa(n.texto, n.ponto, n.altura, rot) for n in linhas])
                        if c[0] < x0 or c[1] < y0 or c[2] > x1 or c[3] > y1:
                            continue
                        if self.livre(c) and corpo.contains(box(*c)):
                            return linhas
        return None

    def perto(self, corpo: Polygon, texto: str, altura: float, passo: float) -> Vetor:
        """Ponto livre para uma marca: dentro do ``corpo`` ou, sem lugar, encostado nele."""
        for area in (corpo, corpo.buffer(altura * 3)):
            for p in _do_meio_para_fora(area, passo):
                if self.livre(caixa(texto, p, altura)):
                    return p
        return corpo.centroid.x, corpo.centroid.y


def _do_meio_para_fora(corpo: Polygon, passo: float) -> Iterator[Vetor]:
    x0, y0, x1, y1 = corpo.bounds
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    # no máximo 10 posições para cada lado: móvel grande anda de mais em mais
    dx, dy = max(passo, (x1 - x0) / 20), max(passo, (y1 - y0) / 20)
    nx, ny = int((x1 - x0) / 2 / dx), int((y1 - y0) / 2 / dy)
    grade = [(i * dx, j * dy) for i in range(-nx, nx + 1) for j in range(-ny, ny + 1)]
    grade.sort(key=lambda d: (round(math.hypot(*d), 3), -d[1], d[0]))
    for x, y in grade:
        yield cx + x, cy + y


def _quebras(nome: str) -> list[list[str]]:
    """O nome numa linha e, com mais de uma palavra, na divisão em duas e em três linhas que
    deixa a maior linha mais curta."""
    p = nome.split() or [nome]
    saida = [[" ".join(p)]]
    duas = [[" ".join(p[:i]), " ".join(p[i:])] for i in range(1, len(p))]
    tres = [
        [" ".join(p[:i]), " ".join(p[i:j]), " ".join(p[j:])]
        for i in range(1, len(p))
        for j in range(i + 1, len(p))
    ]
    for opcoes in (duas, tres):
        if opcoes:
            saida.append(min(opcoes, key=lambda o: max(largura(t, 1) for t in o)))
    return saida


def _empilhar(
    textos: Sequence[tuple[str, float]], centro: Vetor, passo: float, rotacao: float
) -> list[Linha]:
    linhas = []
    for i, (texto, altura) in enumerate(textos):
        desce = (i - (len(textos) - 1) / 2) * passo
        dx, dy = (desce, 0.0) if rotacao else (0.0, -desce)
        linhas.append(Linha(texto, (centro[0] + dx, centro[1] + dy), altura, rotacao))
    return linhas
