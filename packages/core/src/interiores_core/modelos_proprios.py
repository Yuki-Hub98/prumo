"""Modelos próprios: um móvel, porta ou janela editado guardado para reaproveitar em outros
cômodos/projetos.

O modelo é o móvel sem o que é do lugar onde ele estava (id, centro, giro). Medidas, forma,
portas e a montagem por dentro (planejado) vão junto, **com a origem que tinham** — um chute
continua chute no móvel novo (nada é inventado). Onde os modelos ficam guardados (banco) é
assunto da API; aqui é só a conversão.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping
from typing import Any, Literal

from pydantic import TypeAdapter

from interiores_core.modelo import Abertura, Janela, Movel, Porta

DO_LUGAR = frozenset({"id", "centro", "rotacao"})
"""Campos do móvel que dizem onde ele está, não o que ele é."""


def modelo_do_movel(movel: Movel) -> dict[str, Any]:
    """O móvel como modelo (sem posição); pronto para guardar como JSON."""
    dados = movel.model_dump(mode="json", exclude_none=True)
    return {k: v for k, v in dados.items() if k not in DO_LUGAR}


def movel_do_modelo(
    modelo: Mapping[str, Any],
    id_: str,
    centro: tuple[int, int],
    rotacao: int = 0,
    nome: str | None = None,
) -> dict[str, Any]:
    """Um móvel novo a partir do modelo, no lugar pedido (dict do JSON, já validado)."""
    dados = {k: copy.deepcopy(v) for k, v in modelo.items() if k not in DO_LUGAR}
    dados.update(id=id_, centro=list(centro), rotacao=rotacao)
    if nome:
        dados["nome"] = nome
    return Movel.model_validate(dados).model_dump(mode="json", exclude_none=True)


# ------------------------------------------------------------- portas e janelas

DO_LUGAR_ABERTURA = frozenset({"id", "parede", "distancia_inicio", "de", "para", "abre_para"})
"""Campos da porta/janela que dizem onde ela está (parede, posição, cômodos dos lados)."""

FOLHAS_COM_SENTIDO = frozenset({"giro", "camarao", "pivotante"})
"""Folhas de porta que precisam saber para que cômodo abrem."""

_ABERTURA: TypeAdapter[Porta | Janela] = TypeAdapter(Abertura)


def modelo_da_abertura(abertura: Porta | Janela) -> dict[str, Any]:
    """A porta/janela como modelo (sem o lugar); pronto para guardar como JSON."""
    dados = abertura.model_dump(mode="json", exclude_none=True)
    return {k: v for k, v in dados.items() if k not in DO_LUGAR_ABERTURA}


def abertura_do_modelo(
    modelo: Mapping[str, Any],
    id_: str,
    parede: str,
    distancia_inicio: Mapping[str, Any],
    de: str | None = None,
    para: str | None = None,
    abre_para: str | None = None,
) -> dict[str, Any]:
    """Uma porta/janela nova a partir do modelo, na parede pedida (dict do JSON, validado).

    Porta precisa de ``de``/``para``; se a folha gira e ``abre_para`` não veio, abre para
    ``para``."""
    dados = {k: copy.deepcopy(v) for k, v in modelo.items() if k not in DO_LUGAR_ABERTURA}
    dados.update(id=id_, parede=parede, distancia_inicio=dict(distancia_inicio))
    tipo: Literal["porta", "janela"] = dados["tipo"]
    if tipo == "porta":
        dados.update(de=de, para=para)
        if dados.get("folha", "giro") in FOLHAS_COM_SENTIDO:
            dados["abre_para"] = abre_para or para
    return _ABERTURA.validate_python(dados).model_dump(mode="json", exclude_none=True)
