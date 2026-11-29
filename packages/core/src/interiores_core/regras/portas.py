"""Largura mínima das portas do pavimento (limites em ``gerais.LIMITES``, sobrescritos pelo
``[geral]`` do ``regras.toml``).

Uma vez por porta (não por cômodo: a porta liga dois). O mínimo depende do que ela liga:
a de entrada (dá para fora) pede mais; a de banheiro/lavabo aceita menos; as outras, o geral.
Só a largura do vão; folha e batente são do fornecedor.
"""

from __future__ import annotations

from collections.abc import Mapping

from interiores_core import geometria
from interiores_core.modelo import Pavimento, Porta
from interiores_core.validacao import Problema, Severidade

MOLHADOS = frozenset({"banheiro", "lavabo"})


def _cm(mm: float) -> str:
    return f"{mm / 10:.0f} cm"


def minimo(pav: Pavimento, porta: Porta, limites: Mapping[str, int]) -> tuple[int, str]:
    """Largura mínima desta porta e de que tipo ela é ("de entrada", "de banheiro", "")."""
    if "externo" in (porta.de, porta.para):
        return limites["porta_entrada_largura_min"], "de entrada"
    tipos = {c.tipo for c in (pav.comodo(porta.de), pav.comodo(porta.para)) if c is not None}
    if tipos & MOLHADOS:
        return limites["porta_banheiro_largura_min"], "de banheiro"
    return limites["porta_largura_min"], ""


def checar(pav: Pavimento, limites: Mapping[str, int]) -> list[Problema]:
    problemas: list[Problema] = []
    for a in pav.aberturas:
        if not isinstance(a, Porta):
            continue
        minima, qual = minimo(pav, a, limites)
        if a.largura.valor >= minima:
            continue
        parede = pav.parede(a.parede)
        posicao = None
        if parede is not None and geometria.comprimento(parede) > 0:
            u, _ = geometria.direcao(parede)
            d = a.distancia_inicio.valor + a.largura.valor / 2
            posicao = (parede.inicio[0] + u[0] * d, parede.inicio[1] + u[1] * d)
        tipo = f"porta {qual}" if qual else "porta"
        problemas.append(
            Problema(
                severidade=Severidade.AVISO,
                codigo="porta_estreita",
                mensagem=f"{tipo} '{a.id}' com {_cm(a.largura.valor)} de vão: o mínimo é "
                f"{_cm(minima)} (passar móvel, cadeira de rodas, maca)",
                pavimento=pav.id,
                elemento=a.id,
                posicao=posicao,
            )
        )
    return problemas
