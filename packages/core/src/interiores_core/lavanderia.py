"""Peças da lavanderia (cestos, organizadores, varão com cabides, trio de quadros) que o 3D,
a planta e a tela desenham iguais.

Referencial do móvel: costas em -y, frente em +y, em mm. Cada peça é um conjunto: a
quantidade sai da largura, então esticar o móvel acrescenta cestos, cabides ou quadros.
"""

from __future__ import annotations

from interiores_core.catalogo import Simbolo, item_do_tipo
from interiores_core.modelo import Movel

Linhas = list[list[tuple[float, float]]]
Faixa = tuple[float, float]

PASSO_CESTO = 370.0
PASSO_ORGANIZADOR = 220.0
PASSO_QUADRO = 370.0
PASSO_CABIDE = 95.0
ALTURA_MIN_CESTO = 300
"""Mais baixo que isto (mm) é organizador de prateleira (toalhas e produtos), não cesto."""


def _faixas(m: Movel, passo: float, folga: float) -> list[Faixa]:
    """Divide a largura em partes iguais de perto de ``passo``, com ``folga`` entre elas."""
    total = float(m.largura.valor)
    n = max(1, round(total / passo))
    parte = total / n
    return [
        (-total / 2 + i * parte + folga / 2, -total / 2 + (i + 1) * parte - folga / 2)
        for i in range(n)
    ]


def eh_organizador(m: Movel) -> bool:
    return m.altura.valor < ALTURA_MIN_CESTO


def cestos(m: Movel) -> list[Faixa]:
    """Começo e fim (x) de cada cesto ou organizador."""
    if eh_organizador(m):
        return _faixas(m, PASSO_ORGANIZADOR, 20)
    return _faixas(m, PASSO_CESTO, 30)


def quadros(m: Movel) -> list[Faixa]:
    return _faixas(m, PASSO_QUADRO, 90)


def cabides(m: Movel) -> list[float]:
    """Posição (x) de cada cabide no varão."""
    return [(a + b) / 2 for a, b in _faixas(m, PASSO_CABIDE, 0)]


def linhas_planta(m: Movel) -> Linhas:
    """Símbolo na planta (vazio se o tipo não for uma peça daqui)."""
    item = item_do_tipo(m.tipo)
    simbolo = item.simbolo if item else None
    w, d = m.largura.valor / 2, m.profundidade.valor / 2
    if simbolo is Simbolo.CESTOS:
        return [[(b, -d), (b, d)] for _, b in cestos(m)[:-1]]
    if simbolo is Simbolo.VARAO:
        return [[(-w, 0.0), (w, 0.0)], *([(x, -d), (x, d)] for x in cabides(m))]
    return []
