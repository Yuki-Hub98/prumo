"""Churrasqueira de alvenaria: onde fica cada parte (3D, planta e tela usam as mesmas).

Referencial do móvel (costas em -y, frente em +y, x de lado a lado, z do piso), em mm:

- **base** de tijolo até a bancada, com o nicho da lenha na frente;
- **bancada** de granito;
- **boca do fogo**: laterais e fundo de tijolo, braseiro e grelha;
- **viga** em cima da boca, **coifa** em degraus afinando até a **chaminé**, encostada atrás.

O modelo **revestido** é uma torre reta: a mesma base e boca, e daí até o teto na largura
toda, sem viga nem coifa em degraus.

Abaixo de ``ALTURA_REFERENCIA`` as alturas encolhem na mesma proporção.
"""

from __future__ import annotations

from dataclasses import dataclass

from interiores_core.modelo import Movel

PAREDE = 120.0
"""Espessura da alvenaria (meio tijolo rebocado por dentro)."""
BANCADA = 900.0
TAMPO = 40.0
BOCA = 550.0
"""Altura da boca do fogo, da bancada até a viga."""
GRELHA = 250.0
"""Altura da grelha acima da bancada."""
VIGA = 150.0
COIFA = 500.0
CHAMINE_MIN = 320.0
ALTURA_REFERENCIA = BANCADA + BOCA + VIGA + COIFA + 500.0
DEGRAUS_COIFA = 4

Retangulo = tuple[float, float, float, float]
"""x0, y0, x1, y1."""


def eh_revestida(m: Movel) -> bool:
    return (m.modelo or "").startswith("revestida")


@dataclass(frozen=True)
class Medidas:
    w: float
    """Meia largura."""
    d: float
    """Meia profundidade."""
    bancada: float
    """Cota do topo da bancada."""
    grelha: float
    viga: float
    """Cota de baixo da viga (topo da boca)."""
    coifa: float
    """Cota de baixo da coifa (topo da viga)."""
    chamine: float
    """Cota onde a coifa acaba e começa a chaminé."""
    topo: float
    chamine_ret: Retangulo
    boca: Retangulo
    """Vão interno da boca do fogo (entre as laterais e o fundo)."""


def medidas(m: Movel) -> Medidas:
    w, d, h = m.largura.valor / 2, m.profundidade.valor / 2, float(m.altura.valor)
    k = min(1.0, h / ALTURA_REFERENCIA)
    bancada = BANCADA * k
    viga = bancada + BOCA * k
    coifa = viga + VIGA * k
    chamine = coifa + COIFA * k
    cw = min(max(CHAMINE_MIN, w * 0.7), 2 * w - 2 * PAREDE) / 2
    cd = min(CHAMINE_MIN, 2 * d * 0.6)
    p = min(PAREDE, w / 3, d / 3)
    return Medidas(
        w=w,
        d=d,
        bancada=bancada,
        grelha=bancada + GRELHA * k,
        viga=viga,
        coifa=coifa,
        chamine=chamine,
        topo=h,
        chamine_ret=(-cw, -d, cw, -d + cd),
        boca=(-w + p, -d + p, w - p, d),
    )


def linhas_planta(m: Movel) -> list[list[tuple[float, float]]]:
    """Polilinhas do símbolo, no referencial do móvel: a boca do fogo (em U, aberta na
    frente), a grelha e a chaminé com um X (duto que sobe)."""
    md = medidas(m)
    x0, y0, x1, y1 = md.boca
    saida = [[(x0, y1), (x0, y0), (x1, y0), (x1, y1)]]
    n = max(2, round((x1 - x0) / 120))
    for i in range(1, n):
        x = x0 + (x1 - x0) * i / n
        saida.append([(x, y0 + 40), (x, y1 - 40)])
    cx0, cy0, cx1, cy1 = md.chamine_ret
    saida.append([(cx0, cy0), (cx1, cy0), (cx1, cy1), (cx0, cy1), (cx0, cy0)])
    saida.append([(cx0, cy0), (cx1, cy1)])
    saida.append([(cx0, cy1), (cx1, cy0)])
    return saida
