"""Peças da cozinha planejada (coifa, forno de embutir, ripado e balcão divisório) que o 3D,
a planta e a tela desenham iguais.

Referencial do móvel: costas em -y, frente em +y, em mm. O balcão tem o **revestimento** na
frente (lado da sala) e a mureta lisa nas costas (lado da cozinha).
"""

from __future__ import annotations

from interiores_core.catalogo import Simbolo, item_do_tipo
from interiores_core.modelo import Movel

Linhas = list[list[tuple[float, float]]]
Ret = tuple[float, float, float, float]

RIPA = 30.0
"""Largura da ripa; o vão entre duas é parecido (ver :func:`ripas`)."""
PASSO_RIPA = 55.0
DUTO = 280.0
"""Lado do duto da coifa, encostado na parede."""
ABA_COIFA = 60.0
PEDRA_BALCAO = 40.0
"""Espessura do tampo de pedra do balcão, que desce igual nas duas pontas."""
BEIRAL_BALCAO = 20.0
BEIRAL_BAR = 300.0
"""Quanto o tampo do balcão de refeições avança sobre quem senta (frente)."""
BORDA_BAR = 30.0
"""Beiral do balcão de refeições nos outros três lados."""
PEDRA_BAR = 80.0
"""Borda grossa do tampo do balcão de refeições."""
ESPESSURA_RIPA = 20.0
ASSENTO_BANQUETA = 760.0
LARGURA_PORTA = 420.0
"""Largura perto da qual ficam as portas do balcão com armários."""
"""Quanto o tampo passa da mureta, na frente e atrás."""


def ripas(m: Movel) -> list[Ret]:
    """Cada ripa vista de cima (x0, y0, x1, y1): correm na altura (parede) ou na
    profundidade (teto), lado a lado na largura, com a primeira e a última nas bordas."""
    w, d = m.largura.valor / 2, m.profundidade.valor / 2
    n = max(2, round((2 * w - RIPA) / PASSO_RIPA) + 1)
    passo = (2 * w - RIPA) / (n - 1)
    return [(-w + i * passo, -d, -w + i * passo + RIPA, d) for i in range(n)]


def duto(m: Movel) -> Ret:
    w, d = m.largura.valor / 2, m.profundidade.valor / 2
    lado = min(DUTO, 2 * w, 2 * d)
    return (-lado / 2, -d, lado / 2, -d + lado)


def mureta(m: Movel) -> Ret:
    """Corpo do balcão, entre as duas pontas de pedra e recuado do tampo."""
    w, d = m.largura.valor / 2, m.profundidade.valor / 2
    if eh_bar(m):
        return (-w + BORDA_BAR, -d + BORDA_BAR, w - BORDA_BAR, d - min(BEIRAL_BAR, d))
    return (-w + PEDRA_BALCAO, -d + BEIRAL_BALCAO, w - PEDRA_BALCAO, d - BEIRAL_BALCAO)


def eh_bar(m: Movel) -> bool:
    """Balcão de refeições: base ripada recuada e o tampo em balanço na frente."""
    return m.tipo == "balcao" and (m.modelo or "").startswith("bar")


def eh_banqueta(m: Movel) -> bool:
    return m.tipo == "cadeira" and m.modelo == "banqueta_alta"


def ripas_bar(m: Movel) -> list[Ret]:
    """Ripas em pé em volta da base do balcão de refeições (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = mureta(m)
    e = ESPESSURA_RIPA

    def ao_longo(a: float, b: float) -> list[float]:
        n = max(2, round((b - a - RIPA) / PASSO_RIPA) + 1)
        return [a + i * (b - a - RIPA) / (n - 1) for i in range(n)]

    xs, ys = ao_longo(x0, x1), ao_longo(y0 + e, y1 - e)
    return [
        *((x, y1 - e, x + RIPA, y1) for x in xs),
        *((x, y0, x + RIPA, y0 + e) for x in xs),
        *((x0, y, x0 + e, y + RIPA) for y in ys),
        *((x1 - e, y, x1, y + RIPA) for y in ys),
    ]


def tem_armarios(m: Movel) -> bool:
    """Balcão com portas nas costas (lado de quem cozinha)."""
    return (m.modelo or "").startswith("armarios")


def portas_balcao(m: Movel) -> list[tuple[float, float]]:
    """Começo e fim (x) de cada porta do balcão com armários; vazio sem armários."""
    if not tem_armarios(m):
        return []
    x0, _, x1, _ = mureta(m)
    n = max(1, round((x1 - x0) / LARGURA_PORTA))
    passo = (x1 - x0) / n
    return [(x0 + i * passo, x0 + (i + 1) * passo) for i in range(n)]


MOLDURA_NICHO = 45.0
"""Moldura escura em volta de cada nicho iluminado."""


FORRO_NICHO = 12.0
"""Espessura do forro de madeira de cada nicho."""
FUNDO_NICHO = 60.0
"""Fundo falso da coluna: esconde a fiação do LED e o batente do vão atrás."""


def nichos_iluminados(m: Movel) -> list[Ret]:
    """Vão de cada nicho na vista de frente (x0, z0, x1, z1), com z a partir da base."""
    w, h, e = m.largura.valor / 2, float(m.altura.valor), MOLDURA_NICHO
    n = max(1, round(h / 500))
    alto = (h - e * (n + 1)) / n
    return [(-w + e, e + i * (alto + e), w - e, (i + 1) * (alto + e)) for i in range(n)]


def spots(m: Movel) -> list[tuple[float, float]]:
    """Centro de cada spot do forro, em fila no sentido do comprimento."""
    larg, prof = float(m.largura.valor), float(m.profundidade.valor)
    comprido = max(larg, prof)
    n = max(1, round(comprido / 700))
    fila = [-comprido / 2 + (i + 0.5) * comprido / n for i in range(n)]
    return [(p, 0.0) if larg >= prof else (0.0, p) for p in fila]


def _contorno(r: Ret) -> list[tuple[float, float]]:
    x0, y0, x1, y1 = r
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]


def linhas_planta(m: Movel) -> Linhas:
    """Símbolo na planta (vazio se o tipo não for uma peça daqui)."""
    item = item_do_tipo(m.tipo)
    simbolo = item.simbolo if item else None
    w, d = m.largura.valor / 2, m.profundidade.valor / 2
    if simbolo is Simbolo.COIFA:
        return [_contorno(duto(m))]
    if simbolo is Simbolo.FORNO:
        return [[(-w, d - 30), (w, d - 30)]]
    if simbolo is Simbolo.RIPADO:
        return [[(x1, y0), (x1, y1)] for _, y0, x1, y1 in ripas(m)[:-1]]
    if simbolo is Simbolo.BALCAO:
        _, y0, _, _ = mureta(m)
        divisas = [[(b, y0), (b, y0 + 80)] for _, b in portas_balcao(m)[:-1]]
        return [_contorno(mureta(m)), *divisas]
    return []
