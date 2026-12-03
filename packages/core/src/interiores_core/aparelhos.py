"""Ar-condicionado e ventiladores: partes que o 3D, a planta e a tela desenham iguais.

Referencial do móvel (costas em -y, frente em +y, x de lado a lado, z do piso), em mm:

- **ar-condicionado** (split, evaporadora): caixa arredondada presa na parede, aleta de
  saída de ar embaixo na frente;
- **ventilador de teto**: haste do teto ao motor e quatro pás em cruz (a projeção é
  redonda, o diâmetro das pás);
- **ventilador** de coluna ou de parede: cabeça redonda com grade e pás, virada para a
  frente; no piso fica num pedestal (coluna), no alto preso na parede por um suporte.
"""

from __future__ import annotations

import math

from interiores_core.catalogo import Simbolo, item_do_tipo
from interiores_core.modelo import Movel

Linhas = list[list[tuple[float, float]]]

ALETA = 70.0
"""Altura da saída de ar do split (aleta), na parte de baixo da frente."""
PAS = 4
"""Pás do ventilador de teto (em cruz)."""
LARGURA_PA = 0.17
"""Largura da pá, em fração do diâmetro."""
MOTOR = 0.16
"""Diâmetro do motor (teto) / do miolo da cabeça, em fração do diâmetro."""
PROFUNDIDADE_CABECA = 160.0
"""Ventilador de coluna/parede: espessura da cabeça (grade da frente à de trás)."""


def _circulo(cx: float, cy: float, r: float, lados: int = 20) -> list[tuple[float, float]]:
    passo = 2 * math.pi / lados
    pts = [(cx + r * math.cos(i * passo), cy + r * math.sin(i * passo)) for i in range(lados)]
    return [*pts, pts[0]]


def _ret(x0: float, y0: float, x1: float, y1: float) -> list[tuple[float, float]]:
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]


def linhas_ar(m: Movel) -> Linhas:
    """Split visto de cima: a aleta na frente e duas setas do ar saindo."""
    w, d = m.largura.valor / 2, m.profundidade.valor / 2
    saida: Linhas = [[(-w + 30, d - 25), (w - 30, d - 25)]]
    for x in (-w / 2, w / 2):
        saida.append([(x, d - 25), (x, d + 120)])
        saida.append([(x - 35, d + 80), (x, d + 120), (x + 35, d + 80)])
    return saida


def raio_pas(m: Movel) -> float:
    return min(m.largura.valor, m.profundidade.valor) / 2


def linhas_ventilador_teto(m: Movel) -> Linhas:
    """Ventilador de teto visto de cima: o motor no meio e as quatro pás em cruz."""
    r = raio_pas(m)
    meia = r * LARGURA_PA
    miolo = r * MOTOR
    return [
        _circulo(0, 0, miolo, 16),
        _ret(miolo, -meia, r - 20, meia),
        _ret(-(r - 20), -meia, -miolo, meia),
        _ret(-meia, miolo, meia, r - 20),
        _ret(-meia, -(r - 20), meia, -miolo),
    ]


def raio_cabeca(m: Movel) -> float:
    """Raio da cabeça do ventilador de coluna/parede (a grade redonda)."""
    return min(m.largura.valor / 2, max(m.altura.valor / 2, 150.0)) - 5


def linhas_planta(m: Movel) -> Linhas:
    """Símbolo do aparelho na planta (vazio se o tipo não for um aparelho daqui)."""
    item = item_do_tipo(m.tipo)
    simbolo = item.simbolo if item else None
    if simbolo is Simbolo.AR_CONDICIONADO:
        return linhas_ar(m)
    if simbolo is Simbolo.VENTILADOR_TETO:
        return linhas_ventilador_teto(m)
    if simbolo is Simbolo.VENTILADOR:
        return linhas_ventilador(m)
    return []


def linhas_ventilador(m: Movel) -> Linhas:
    """Ventilador de coluna/parede visto de cima: a cabeça (vista de lado, um retângulo
    fino) na frente e, no piso, o pé redondo."""
    w, d = m.largura.valor / 2, m.profundidade.valor / 2
    r = raio_cabeca(m)
    y1 = d - 10
    y0 = max(-d, y1 - PROFUNDIDADE_CABECA)
    saida: Linhas = [_ret(-r, y0, r, y1)]
    if m.ocupa_piso:
        saida.append(_circulo(0, 0, min(w, d) * 0.8))
    else:
        saida.append(_ret(-30, -d, 30, y0))  # suporte da parede até a cabeça
    return saida
