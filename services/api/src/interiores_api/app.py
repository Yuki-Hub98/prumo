"""Aplicação FastAPI: monta rotas, CORS e a tradução de erros do domínio para HTTP.

Rodar: ``uv run interiores-api`` (porta ``API_PORT``, padrão 8010). Documentação
interativa em ``/docs``; o OpenAPI (``/openapi.json``) gera os tipos do frontend.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import structlog
from fastapi import Depends, FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import Engine
from sqlalchemy.exc import DataError

from interiores_api import __version__
from interiores_api.config import Config
from interiores_api.exportar import exportar
from interiores_api.fila import Fila, FilaArq
from interiores_api.permissoes import SemPermissaoError, autorizar
from interiores_api.rotas import geral, moveis, planta, projetos, referencias, render, variacoes
from interiores_api.rotas_contas import entrada, gerenciar, minha_conta, pessoas
from interiores_api.visao import IaFalhouError, IaIndisponivelError
from interiores_banco.arquivos import ConflitoDeSincronizacaoError
from interiores_banco.conexao import criar_engine
from interiores_banco.repositorio import ConflitoDeVersaoError, ProjetoInexistenteError
from interiores_core.edicao import EdicaoInvalidaError

log = structlog.get_logger("interiores.api")


def _erro(codigo: int, tipo: str, mensagem: str, **extra: object) -> JSONResponse:
    return JSONResponse({"erro": tipo, "mensagem": mensagem, **extra}, status_code=codigo)


def criar_app(
    config: Config | None = None, engine: Engine | None = None, fila: Fila | None = None
) -> FastAPI:
    config = config or Config.do_ambiente()

    @asynccontextmanager
    async def ciclo(app: FastAPI) -> AsyncIterator[None]:
        app.state.config = config
        app.state.engine = engine or criar_engine(config.banco_url)
        app.state.fila = fila or FilaArq(config.redis)
        log.info("api iniciada", porta=config.porta, exportar=config.exportar)
        yield
        if engine is None:
            app.state.engine.dispose()

    app = FastAPI(
        title="Interiores",
        version=__version__,
        description="Projetos de interiores a partir de medidas reais (mm, com origem).",
        lifespan=ciclo,
        # sem o OpenAPI, /docs e /redoc também somem
        openapi_url="/openapi.json" if config.documentacao else None,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.cors,
        allow_credentials=True,  # o cookie da sessão
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Content-Disposition"],  # a tela lê o nome do arquivo exportado
    )
    app.include_router(entrada)
    for rotas in (
        minha_conta, gerenciar, pessoas,
        projetos, planta, moveis, variacoes, render, geral, referencias, exportar,
    ):  # fmt: skip
        app.include_router(rotas, dependencies=[Depends(autorizar)])

    @app.get("/saude", tags=["infra"])
    def saude() -> dict[str, str]:
        return {"status": "ok", "versao": __version__}

    @app.exception_handler(SemPermissaoError)
    async def sem_permissao(_: Request, e: SemPermissaoError) -> JSONResponse:
        return _erro(e.status, e.erro, str(e))

    @app.exception_handler(ProjetoInexistenteError)
    @app.exception_handler(KeyError)
    async def nao_encontrado(_: Request, e: Exception) -> JSONResponse:
        mensagem = e.args[0] if e.args else str(e)
        return _erro(status.HTTP_404_NOT_FOUND, "nao_encontrado", str(mensagem))

    @app.exception_handler(ConflitoDeVersaoError)
    async def conflito_versao(_: Request, e: ConflitoDeVersaoError) -> JSONResponse:
        return _erro(status.HTTP_409_CONFLICT, "versao", str(e), versao_atual=e.atual)

    @app.exception_handler(ConflitoDeSincronizacaoError)
    async def conflito_arquivos(_: Request, e: ConflitoDeSincronizacaoError) -> JSONResponse:
        return _erro(status.HTTP_409_CONFLICT, "arquivos", str(e))

    @app.exception_handler(IaIndisponivelError)
    async def ia_desligada(_: Request, e: IaIndisponivelError) -> JSONResponse:
        return _erro(status.HTTP_503_SERVICE_UNAVAILABLE, "ia_desligada", str(e))

    @app.exception_handler(IaFalhouError)
    async def ia_falhou(_: Request, e: IaFalhouError) -> JSONResponse:
        return _erro(status.HTTP_502_BAD_GATEWAY, "ia_falhou", str(e))

    @app.exception_handler(EdicaoInvalidaError)
    @app.exception_handler(ValueError)
    async def invalida(_: Request, e: Exception) -> JSONResponse:
        return _erro(status.HTTP_422_UNPROCESSABLE_CONTENT, "edicao_invalida", str(e))

    @app.exception_handler(DataError)
    async def nao_cabe_no_banco(_: Request, e: DataError) -> JSONResponse:
        # número grande demais ou caractere que o Postgres não guarda; o detalhe só no log
        log.warning("dado recusado pelo banco", erro=str(e.orig))
        return _erro(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "edicao_invalida",
            "há um valor que não dá para guardar (número grande demais ou caractere inválido)",
        )

    return app


def rodar() -> None:
    """``uv run interiores-api``: sobe o servidor (uvicorn) na porta configurada."""
    import uvicorn

    config = Config.do_ambiente()
    uvicorn.run(criar_app(config), host=config.host, port=config.porta)


def openapi(saida: str = "frontend/src/api/openapi.json") -> None:
    """Grava o OpenAPI sem subir servidor nem banco (os tipos do frontend saem dele)."""
    import json
    from pathlib import Path

    esquema = criar_app(Config(), engine=object()).openapi()  # type: ignore[arg-type]
    Path(saida).write_text(
        json.dumps(esquema, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
