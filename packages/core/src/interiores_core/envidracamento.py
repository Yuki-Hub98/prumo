"""Envidraçamento (varanda/sacada de vidro): onde ficam as folhas, os montantes e o símbolo.

O modelo é :class:`~interiores_core.modelo.Envidracamento` (na estrutura do pavimento, preso
a uma parede). Aqui ficam as contas que a planta (DXF), a tela do editor e o 3D dividem:

- :func:`trecho`: o pedaço do eixo da parede ocupado, com a direção e a normal;
- :func:`folhas`: de onde a onde vai cada folha retrátil (mm do começo do envidraçamento);
- :func:`montantes`: onde ficam os montantes de alumínio do guarda-corpo de vidro;
- :func:`linhas_planta`: o símbolo na planta (vidro, juntas das folhas e setas para o canto
  onde elas recolhem; na sacada aberta, o vidro do guarda-corpo e os montantes; com mureta,
  as faces dela).
"""

from __future__ import annotations

from dataclasses import dataclass

from interiores_core import geometria
from interiores_core.modelo import Envidracamento, Pavimento

Pt = tuple[float, float]
Linhas = list[list[Pt]]

VIDRO = 10.0
"""mm: espessura do vidro das folhas e do guarda-corpo."""
JUNTA = 40.0
"""mm: meio comprimento do risco de junta entre folhas, na planta."""
SETA = 600.0
"""mm: comprimento da seta que mostra para onde as folhas recolhem, na planta."""
MONTANTE = 40.0
"""mm: lado do montante (perfil quadrado de alumínio) do guarda-corpo de vidro."""


@dataclass(frozen=True)
class Trecho:
    a: Pt
    """Ponto do eixo da parede onde o envidraçamento começa."""
    b: Pt
    """Onde ele acaba."""
    u: Pt
    """Direção da parede (unitária)."""
    n: Pt
    """Normal da parede (unitária, para o lado ``lado_a``)."""
    meia: float
    """Meia espessura da parede."""
    d0: float
    """Distância do início da parede até ``a``."""
    comprimento: float

    def em(self, ao_longo: float, para_o_lado: float = 0.0) -> Pt:
        """Ponto a ``ao_longo`` mm de ``a`` (na direção da parede) e ``para_o_lado`` mm na
        normal."""
        return (
            self.a[0] + self.u[0] * ao_longo + self.n[0] * para_o_lado,
            self.a[1] + self.u[1] * ao_longo + self.n[1] * para_o_lado,
        )


def trecho(pav: Pavimento, e: Envidracamento) -> Trecho | None:
    parede = pav.parede(e.parede)
    if parede is None or geometria.comprimento(parede) == 0:
        return None
    u, n = geometria.direcao(parede)
    d0, larg = float(e.distancia_inicio.valor), float(e.largura.valor)
    a = (parede.inicio[0] + u[0] * d0, parede.inicio[1] + u[1] * d0)
    b = (a[0] + u[0] * larg, a[1] + u[1] * larg)
    return Trecho(a, b, u, n, parede.espessura.valor / 2, d0, larg)


def folhas(e: Envidracamento) -> list[tuple[float, float]]:
    """De onde a onde (mm, a partir do começo do envidraçamento) vai cada folha fechada
    (nenhuma na sacada aberta)."""
    n = e.n_folhas
    if n == 0:
        return []
    larg = e.largura.valor / n
    return [(i * larg, (i + 1) * larg) for i in range(n)]


def montantes(e: Envidracamento) -> list[float]:
    """Centro de cada montante do guarda-corpo de vidro (mm do começo do envidraçamento): um
    em cada ponta, junto da parede, e um entre cada painel. Vazio sem guarda-corpo de vidro."""
    if e.guarda_corpo != "vidro":
        return []
    n = e.n_paineis_guarda_corpo
    c = float(e.largura.valor)
    meio = MONTANTE / 2
    return [meio + (c - MONTANTE) * i / n for i in range(n + 1)]


def _seta(t: Trecho, de: float, ate: float, lado: float) -> Linhas:
    sentido = 1.0 if ate > de else -1.0
    ponta = t.em(ate, lado)
    asa = 90.0
    return [
        [t.em(de, lado), ponta],
        [
            t.em(ate - sentido * asa, lado + asa * 0.6),
            ponta,
            t.em(ate - sentido * asa, lado - asa * 0.6),
        ],
    ]


def linhas_planta(pav: Pavimento, e: Envidracamento) -> Linhas:
    """Símbolo do envidraçamento na planta, em coordenadas do pavimento."""
    t = trecho(pav, e)
    if t is None:
        return []
    c = t.comprimento
    aberto = e.em_cima == "aberto"
    saida: Linhas = []
    if not aberto or e.guarda_corpo == "vidro":  # o vidro (das folhas ou do guarda-corpo)
        saida += [[t.em(0, lado), t.em(c, lado)] for lado in (-VIDRO, VIDRO)]
    for x0, _ in folhas(e)[1:]:
        saida.append([t.em(x0, -JUNTA), t.em(x0, JUNTA)])
    if e.guarda_corpo == "alvenaria":  # mureta abaixo do corte: as faces dela
        saida += [[t.em(0, lado), t.em(c, lado)] for lado in (-t.meia, t.meia)]
    if aberto:  # sacada aberta: os montantes do guarda-corpo e nada recolhe
        m = MONTANTE / 2
        for x in montantes(e):
            saida.append([t.em(x - m, -m), t.em(x + m, -m), t.em(x + m, m), t.em(x - m, m),
                          t.em(x - m, -m)])  # fmt: skip
        return saida
    # setas para o canto onde as folhas recolhem (no meio do comprimento, junto do vidro)
    lado = t.meia * 0.55
    meio = c / 2
    passo = min(SETA, c / 3)
    if e.recolhe in ("inicio", "ambos"):
        saida += _seta(t, meio, meio - passo, lado)
    if e.recolhe in ("fim", "ambos"):
        saida += _seta(t, meio, meio + passo, lado)
    return saida
