"""Peças da sala: sofá-cama retrátil (3D e planta desenham igual) e os planejados prontos
(rack da TV e móvel baixo de trás do sofá).

Referencial do móvel: costas em -y, frente em +y, em mm. No sofá, a profundidade do móvel é
a dos assentos esticados; o corpo (encosto, braços e assento recolhido) tem no máximo
``CORPO_SOFA``.
"""

from __future__ import annotations

from dataclasses import dataclass

from interiores_core.modelo import Movel

PONTAS = "sofa_cama_3"
CAMA = "sofa_cama_3_aberto"
CORPO_SOFA = 900.0
ENCOSTO_SOFA = 200.0
BRACO_SOFA = 180.0
LUGAR_SOFA = 650.0
"""Largura de cada lugar, para saber quantos cabem quando o sofá é esticado."""

Linhas = list[list[tuple[float, float]]]


@dataclass(frozen=True)
class Assento:
    x0: float
    x1: float
    frente: float
    """y da borda da frente do assento."""
    esticado: bool


@dataclass(frozen=True)
class SofaCama:
    encosto: float
    """y da face da frente do encosto."""
    corpo: float
    """y da frente do corpo (braços e assentos recolhidos)."""
    braco: float
    """Largura de cada braço."""
    assentos: tuple[Assento, ...]


def eh_sofa_cama(m: Movel) -> bool:
    return m.tipo == "sofa" and m.forma is None and m.modelo in (PONTAS, CAMA)


def sofa_cama(m: Movel) -> SofaCama:
    """Divisão do sofá: no modelo de pontas, só o primeiro e o último assento esticam; no
    aberto, todos (vira cama)."""
    w, d = m.largura.valor / 2, m.profundidade.valor / 2
    corpo = -d + min(CORPO_SOFA, 2 * d)
    braco = min(BRACO_SOFA, w / 4)
    livre = 2 * (w - braco)
    n = max(1, round(livre / LUGAR_SOFA))
    passo = livre / n
    assentos = []
    for i in range(n):
        estica = d > corpo and (m.modelo == CAMA or i in (0, n - 1))
        x0 = -w + braco + i * passo
        assentos.append(Assento(x0, x0 + passo, d if estica else corpo, estica))
    return SofaCama(-d + min(ENCOSTO_SOFA, 2 * d / 3), corpo, braco, tuple(assentos))


def linhas_planta(m: Movel) -> Linhas:
    """Encosto, braços, assentos e a frente recolhida, vistos de cima (só no sofá-cama)."""
    if not eh_sofa_cama(m):
        return []
    w, d = m.largura.valor / 2, m.profundidade.valor / 2
    s = sofa_cama(m)
    linhas: Linhas = [[(-w, s.encosto), (w, s.encosto)]]
    for lado in (-1, 1):
        dentro, fora = lado * (w - s.braco), lado * w
        linhas.append([(dentro, s.encosto), (dentro, s.corpo), (fora, s.corpo)])
    for a in s.assentos:
        linhas.append([(a.x0, s.encosto), (a.x0, a.frente), (a.x1, a.frente), (a.x1, s.encosto)])
    if any(a.esticado for a in s.assentos):  # onde termina o assento e começa a parte que corre
        linhas += [[(a.x0, s.corpo), (a.x1, s.corpo)] for a in s.assentos if a.esticado]
    return [[(x, min(y, d)) for x, y in pl] for pl in linhas]


# ---------------------------------------------------------------- planejados prontos

PLANEJADOS_PRONTOS = {("rack", "tv_portas"), ("aparador", "atras_sofa")}
"""(tipo, modelo) do catálogo que já entram montados por dentro (com ``construcao``)."""
