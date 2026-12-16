"""Fotos de referência: subir, paleta, variação parecida, IA de visão (falsa) e apagar."""

from collections.abc import Iterator
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import Engine

from interiores_api import visao
from interiores_api.app import criar_app
from interiores_api.config import Config
from interiores_core.referencias import AnaliseFoto

BASE = "/projetos/casa"


def _foto() -> bytes:
    img = Image.new("RGB", (300, 200), (232, 226, 216))
    img.paste((139, 90, 43), (0, 140, 300, 200))
    saida = BytesIO()
    img.save(saida, "JPEG")
    return saida.getvalue()


def _subir(api: TestClient, nome: str = "Quarto Pinterest.jpg", dados: bytes | None = None) -> Any:
    return api.post(
        f"{BASE}/comodos/quarto/referencias", params={"nome": nome},
        content=dados if dados is not None else _foto(), headers={"Content-Type": "image/jpeg"},
    )  # fmt: skip


def test_subir_ver_paleta_e_apagar(api: TestClient, projetos: Path) -> None:
    r = _subir(api)
    assert r.status_code == 201, r.text
    f = r.json()
    assert f["nome"] == "quarto-pinterest.jpg" and f["tipo"] == "image/jpeg"
    assert f["paleta"][0]["fracao"] > 0.5  # a parede bege ocupa mais
    # variação pela paleta: parede clara, piso de madeira
    assert f["variacao"]["comodo"] == "quarto" and f["variacao"]["cores"]["piso"]
    assert f["analise"] is None and f["sugestoes"] == []
    arquivo = projetos / "casa" / "referencias" / "quarto" / "quarto-pinterest.jpg"
    assert arquivo.read_bytes() == _foto()  # copiada para a pasta versionada
    # a mesma foto de novo: não duplica
    assert _subir(api, "outro nome.jpg").json()["id"] == f["id"]
    assert [x["id"] for x in api.get(f"{BASE}/comodos/quarto/referencias").json()] == [f["id"]]
    img = api.get(f"{BASE}/referencias/{f['id']}/arquivo")
    assert img.status_code == 200 and img.headers["content-type"] == "image/jpeg"
    assert img.content == _foto()
    assert api.delete(f"{BASE}/referencias/{f['id']}").status_code == 204
    assert not arquivo.exists()
    assert api.get(f"{BASE}/referencias/{f['id']}/arquivo").status_code == 404


def test_erros(api: TestClient) -> None:
    assert _subir(api, dados=b"nao sou foto").status_code == 422
    r = api.post(f"{BASE}/comodos/nao-tem/referencias", params={"nome": "x.jpg"}, content=_foto())
    assert r.status_code == 404
    f = _subir(api).json()
    # sem ANTHROPIC_API_KEY: análise desligada (503), e a tela sabe disso por /ia
    assert api.get("/ia").json()["visao"] is False
    r = api.post(f"{BASE}/referencias/{f['id']}/analisar")
    assert r.status_code == 503 and r.json()["erro"] == "ia_desligada"


ANALISE = {
    "estilo": "escandinavo",
    "descricao": "quarto claro com madeira escura",
    "cores": {"parede": "#EEEAE4", "piso": "#8B5A2B", "teto": "#FFFFFF"},
    "materiais": ["madeira escura", "linho"],
    "moveis": [
        {"tipo": "guarda_roupa", "descricao": "guarda-roupa de madeira escura com perfil",
         "cor": "#5C3F2B", "acabamento": "madeira_escura", "puxador": "perfil"},
    ],
}  # fmt: skip


class _ClienteFalso:
    """Faz o papel do anthropic.Anthropic: guarda o pedido e devolve a análise pronta."""

    def __init__(self, recusa: bool = False) -> None:
        self.pedidos: list[dict[str, Any]] = []
        self.recusa = recusa
        self.beta = SimpleNamespace(messages=SimpleNamespace(parse=self._parse))

    def _parse(self, **pedido: Any) -> Any:
        self.pedidos.append(pedido)
        return SimpleNamespace(
            stop_reason="refusal" if self.recusa else "end_turn",
            parsed_output=None if self.recusa else AnaliseFoto.model_validate(ANALISE),
            model=pedido["model"], usage=SimpleNamespace(input_tokens=1, output_tokens=1),
        )  # fmt: skip


@pytest.fixture
def api_com_ia(
    engine: Engine, projetos: Path, fila: Any, entrar: Any
) -> Iterator[tuple[TestClient, _ClienteFalso]]:
    falso = _ClienteFalso()
    config = Config(pasta_projetos=projetos, ia_chave="sk-teste")
    original = visao.anthropic.Anthropic
    visao.anthropic.Anthropic = lambda **_: falso  # type: ignore[assignment,misc]
    try:
        with TestClient(criar_app(config, engine, fila)) as cliente:
            entrar(cliente)
            yield cliente, falso
    finally:
        visao.anthropic.Anthropic = original  # type: ignore[misc]


def test_analise_pela_ia(api_com_ia: tuple[TestClient, _ClienteFalso]) -> None:
    api, falso = api_com_ia
    assert api.get("/ia").json() == {"visao": True, "modelo": "claude-opus-5-5"}
    f = _subir(api).json()
    r = api.post(f"{BASE}/referencias/{f['id']}/analisar")
    assert r.status_code == 200, r.text
    a = r.json()
    assert a["analise"]["estilo"] == "escandinavo" and a["analisada_em"]
    # a variação passa a seguir a IA (cores das superfícies)
    assert a["variacao"]["cores"]["parede"] == "#EEEAE4"
    # o pedido: foto em JPEG reduzida, vocabulário do projeto, fallback de recusa ligado
    p = falso.pedidos[0]
    assert p["model"] == "claude-opus-5-5" and p["fallbacks"] == "default"
    assert p["betas"] == [visao.FALLBACK] and p["output_format"] is AnaliseFoto
    img, texto = p["messages"][0]["content"]
    assert img["source"]["media_type"] == "image/jpeg" and "madeira_escura" in texto["text"]
    # sugestões para os móveis do cômodo do mesmo tipo (o guarda-roupa da casa)
    ss = {(x["movel"], x["campo"], x["valor"]) for x in a["sugestoes"]}
    assert ("guarda-roupa", "puxador", "perfil") in ss
    assert a["variacao"]["cores"]["moveis"] == {"guarda_roupa": "#5C3F2B"}
    # a análise fica guardada
    assert api.get(f"{BASE}/comodos/quarto/referencias").json()[0]["analise"]["estilo"]


def test_recusa_da_ia(api_com_ia: tuple[TestClient, _ClienteFalso]) -> None:
    api, falso = api_com_ia
    falso.recusa = True
    f = _subir(api).json()
    r = api.post(f"{BASE}/referencias/{f['id']}/analisar")
    assert r.status_code == 502 and r.json()["erro"] == "ia_falhou"
