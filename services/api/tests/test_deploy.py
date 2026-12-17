"""O que muda no deploy: documentação fechada e limite de tempo do render."""

from fastapi.testclient import TestClient

from interiores_api.app import criar_app
from interiores_api.config import Config


def _codigos(config: Config) -> list[int]:
    cliente = TestClient(criar_app(config, engine=object()))  # type: ignore[arg-type]
    return [cliente.get(u).status_code for u in ("/docs", "/redoc", "/openapi.json", "/saude")]


def test_documentacao_fecha_no_deploy(monkeypatch) -> None:
    assert _codigos(Config()) == [200, 200, 200, 200]
    monkeypatch.setenv("API_DOCUMENTACAO", "0")
    assert _codigos(Config.do_ambiente()) == [404, 404, 404, 200]


def test_worker_espera_mais_que_o_render() -> None:
    from interiores_render.gerar import TEMPO_MAXIMO
    from interiores_worker.fila import Configuracao

    assert Configuracao.job_timeout > TEMPO_MAXIMO
