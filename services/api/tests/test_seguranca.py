"""Ataques comuns contra a API: têm de ser recusados sem estragar nada nem dar erro interno."""

import struct
import zlib
from typing import Any

import pytest
from fastapi.testclient import TestClient

from interiores_banco import referencias, renders
from interiores_core.medidas import LIMITE_MM

ATAQUES = [
    "' OR '1'='1",
    "'; DROP TABLE projeto; --",
    "' || pg_sleep(5) || '",
    "../../../../etc/passwd",
    "<script>alert(1)</script>",
    "\x00",
]
FOTOS = "/projetos/casa/comodos/quarto/referencias"


def _pe(valor: int) -> dict[str, Any]:
    return {"pe_direito": {"valor": valor, "origem": "estimada"}}


@pytest.mark.parametrize("texto", ATAQUES)
def test_texto_de_ataque_nos_campos(api: TestClient, texto: str) -> None:
    for login, senha in ((texto, "x"), ("dona", texto)):
        assert api.post("/sessao", json={"login": login, "senha": senha}).status_code in (401, 422)
    respostas = [
        api.get("/projetos/casa/renders", params={"comodo": texto}),
        api.get("/projetos/casa/pavimentos/terreo/tinta", params={"variacao": texto}),
        api.post("/projetos", json={"codigo": texto, "imovel": "casa", "pavimento": _pe(2700)}),
        api.post("/modelos-proprios", json={"projeto": texto, "comodo": texto, "movel": texto}),
    ]
    assert all(r.status_code < 500 for r in respostas), respostas
    assert [p["codigo"] for p in api.get("/projetos").json()] == ["casa"]  # nada sumiu nem entrou


def test_texto_perigoso_fica_guardado_como_texto(api: TestClient) -> None:
    apelido = "'; DROP TABLE projeto; -- <script>alert(1)</script>"
    corpo = {"codigo": "outra", "imovel": "casa", "apelido": apelido, "pavimento": _pe(2700)}
    assert api.post("/projetos", json=corpo).status_code == 201
    assert {p["codigo"]: p["apelido"] for p in api.get("/projetos").json()}["outra"] == apelido


def test_medida_absurda(api: TestClient) -> None:
    for i, valor in enumerate((LIMITE_MM + 1, 10**30, -1)):
        corpo = {"codigo": f"x{i}", "imovel": "casa", "pavimento": _pe(valor)}
        assert api.post("/projetos", json=corpo).status_code == 422
    longe = {
        "id": "longe", "inicio": [0, 0], "fim": [LIMITE_MM + 1, 0],
        "espessura": {"valor": 150, "origem": "estimada"}, "lado_a": "externo", "lado_b": "externo",
    }  # fmt: skip
    versao = api.get("/projetos/casa").json()["versao"]
    r = api.post("/projetos/casa/pavimentos/terreo/paredes", params={"versao": versao}, json=longe)
    assert r.status_code == 422


def _png(lado: int) -> bytes:
    """PNG todo preto: poucos kB no arquivo, gigabytes se for aberto."""

    def bloco(tipo: bytes, dados: bytes) -> bytes:
        soma = struct.pack(">I", zlib.crc32(tipo + dados))
        return struct.pack(">I", len(dados)) + tipo + dados + soma

    cabecalho = struct.pack(">IIBBBBB", lado, lado, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + bloco(b"IHDR", cabecalho)
        + bloco(b"IDAT", zlib.compress(b"\0" * 1000))
        + bloco(b"IEND", b"")
    )


@pytest.mark.parametrize(
    "dados",
    [b"<html><script>alert(1)</script>", b"MZ" + b"\0" * 500, b"GIF89a\1\0\1\0\0\0\0;",
     _png(8_000), _png(30_000), b"\0" * (referencias.LIMITE + 1)],
    ids=["html", "programa", "gif", "bomba", "bomba-maior", "grande-demais"],
)  # fmt: skip
def test_arquivo_disfarcado_de_foto(api: TestClient, dados: bytes) -> None:
    r = api.post(FOTOS, params={"nome": "../../x.png"}, content=dados)
    assert r.status_code == 422, r.text
    assert api.get(FOTOS).json() == []


def test_fila_de_render_tem_limite_por_pessoa(
    api: TestClient, fila: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(renders, "NA_FILA_POR_DONO", 2)
    url = "/projetos/casa/comodos/quarto/renders"
    codigos = [
        api.post(url, json={"vistas": [v]}).status_code for v in ("cama", "porta", "superior")
    ]
    assert codigos == [202, 202, 422] and len(fila.ids) == 2


def test_fotos_por_projeto_tem_limite(api: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(referencias, "FOTOS_POR_PROJETO", 0)
    from io import BytesIO

    from PIL import Image

    saida = BytesIO()
    Image.new("RGB", (20, 20)).save(saida, "PNG")
    assert api.post(FOTOS, params={"nome": "a.png"}, content=saida.getvalue()).status_code == 422
