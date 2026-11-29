"""IA de visão: a foto de referência lida pela API da Claude.

A foto (reduzida, em JPEG) vai para a Claude com o vocabulário do projeto (tipos de móvel,
acabamentos, puxadores, pés); a resposta volta validada como
:class:`~interiores_core.referencias.AnaliseFoto`. O que fazer com ela (variação, sugestões)
é regra do core. Serviço externo: custa por foto e manda a imagem para fora — só roda
quando a pessoa pede, e só com ``ANTHROPIC_API_KEY`` configurada.
"""

from __future__ import annotations

import base64
import json
from typing import Any

import anthropic
import structlog

from interiores_core.referencias import AnaliseFoto, opcoes_para_a_ia
from interiores_relatorios.foto import para_ia

log = structlog.get_logger("interiores.api.visao")

MODELO = "claude-opus-5-5"
FALLBACK = "server-side-fallback-2026-07-01"
"""Se o modelo recusar a foto, o servidor tenta outro na mesma chamada (``fallbacks``)."""

SISTEMA = """Você ajuda num sistema de projeto de interiores (Brasil). Recebe a foto de \
referência de um cômodo (de uma revista, do Pinterest, de um quarto parecido) e descreve o \
que dá para levar dela para o projeto, em português.

Regras:
- Cores em hexadecimal #RRGGBB, como aparecem na foto (luz natural; não invente se a \
superfície não aparece: deixe sem valor).
- Use só os tipos de móvel e as opções (acabamento, puxador, pés) da lista dada; um móvel \
que não tem tipo na lista vai como "outro". Sem certeza de uma opção, deixe sem valor.
- Descrições curtas e concretas (material, cor, forma), sem adjetivo de propaganda."""


class IaIndisponivelError(RuntimeError):
    """Sem chave da API: a análise por IA está desligada."""


class IaFalhouError(RuntimeError):
    """A chamada à IA não deu certo (rede, limite, recusa ou resposta inválida)."""


def _pedido(tipo_comodo: str) -> str:
    opcoes = json.dumps(opcoes_para_a_ia(), ensure_ascii=False)
    return (
        f"Esta é a foto de referência para um cômodo do tipo '{tipo_comodo}'. "
        f"Vocabulário do projeto: {opcoes}. Descreva o estilo, as cores de parede, piso e "
        "teto, os materiais e os móveis que aparecem."
    )


def analisar(
    dados: bytes,
    tipo_comodo: str,
    chave: str | None,
    modelo: str = MODELO,
    cliente: Any = None,
) -> AnaliseFoto:
    """Manda a foto para a IA e devolve a análise validada. ``cliente``: para testes."""
    if cliente is None:
        if not chave:
            raise IaIndisponivelError(
                "análise por IA desligada: defina ANTHROPIC_API_KEY no .env da API"
            )
        cliente = anthropic.Anthropic(api_key=chave, timeout=180.0)
    jpeg, mime = para_ia(dados)
    conteudo = [
        {
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": mime,
                "data": base64.b64encode(jpeg).decode(),
            },
        },
        {"type": "text", "text": _pedido(tipo_comodo)},
    ]
    try:
        resposta = cliente.beta.messages.parse(
            model=modelo,
            max_tokens=16000,
            betas=[FALLBACK],
            fallbacks="default",
            output_config={"effort": "medium"},
            system=SISTEMA,
            messages=[{"role": "user", "content": conteudo}],
            output_format=AnaliseFoto,
        )
    except anthropic.AuthenticationError as e:
        raise IaFalhouError("a chave da API da Claude foi recusada (ANTHROPIC_API_KEY)") from e
    except anthropic.RateLimitError as e:
        raise IaFalhouError("limite de uso da API da Claude: tente de novo em instantes") from e
    except anthropic.APIStatusError as e:
        raise IaFalhouError(f"a API da Claude respondeu {e.status_code}: {e.message}") from e
    except anthropic.APIConnectionError as e:
        raise IaFalhouError("sem conexão com a API da Claude") from e
    log.info(
        "foto analisada",
        modelo=getattr(resposta, "model", modelo),
        entrada=getattr(resposta.usage, "input_tokens", None),
        saida=getattr(resposta.usage, "output_tokens", None),
        pedido=getattr(resposta, "_request_id", None),
    )
    if resposta.stop_reason == "refusal":
        raise IaFalhouError("a IA não quis analisar esta foto")
    analise = resposta.parsed_output
    if not isinstance(analise, AnaliseFoto):
        raise IaFalhouError(f"a IA não devolveu a análise (parou por {resposta.stop_reason})")
    return analise
