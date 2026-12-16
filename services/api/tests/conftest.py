"""API contra um Postgres temporário (testcontainers), com o projeto exportado
numa pasta temporária. Sem Docker, os testes da API são pulados."""

import os
import shutil
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text

from interiores_api.app import criar_app
from interiores_api.config import Config
from interiores_banco import arquivos, contas
from interiores_banco.conexao import sessao
from interiores_banco.migrar import atualizar

CASA = Path(__file__).resolve().parents[3] / "packages" / "core" / "tests" / "dados" / "casa"


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    url = os.environ.get("INTERIORES_BANCO_TESTE_URL")
    if url:
        eng = create_engine(url)
        yield eng
        eng.dispose()
        return
    if shutil.which("docker") is None:
        pytest.skip("sem Docker: testes da API pulados")
    from testcontainers.community.postgres import PostgresContainer

    with PostgresContainer("postgres:16.11", driver="psycopg") as pg:
        eng = create_engine(pg.get_connection_url())
        yield eng
        eng.dispose()


@pytest.fixture
def projetos(engine: Engine, tmp_path: Path) -> Path:
    """Banco zerado + a casa congelada importada; devolve a pasta de projetos."""
    with engine.begin() as c:
        c.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    atualizar(engine)
    pasta = tmp_path / "projetos"
    shutil.copytree(CASA, pasta / "casa")
    with sessao(engine) as s:
        arquivos.importar(s, pasta / "casa")
        contas.criar_admin(s, "dona", SENHA, "Dona da Casa")
    return pasta


SENHA = "prumo-de-teste"


Entrar = Callable[[TestClient], None]


@pytest.fixture
def entrar() -> Entrar:
    """Faz login no cliente como a dona da casa, que é admin."""

    def _entrar(cliente: TestClient) -> None:
        r = cliente.post("/sessao", json={"login": "dona", "senha": SENHA})
        assert r.status_code == 200, r.text

    return _entrar


class FilaFalsa:
    """Guarda os ids em vez de mandar para o Redis."""

    def __init__(self) -> None:
        self.ids: list[int] = []

    def enfileirar(self, render_id: int) -> None:
        self.ids.append(render_id)


@pytest.fixture
def fila() -> FilaFalsa:
    return FilaFalsa()


@pytest.fixture
def api(engine: Engine, projetos: Path, fila: FilaFalsa, entrar: Entrar) -> Iterator[TestClient]:
    config = Config(pasta_projetos=projetos)
    with TestClient(criar_app(config, engine, fila)) as cliente:
        entrar(cliente)
        yield cliente
