"""Exportar a casa ou um cômodo: planilha, PDF, DXF, JSON e tudo junto."""

import json
from io import BytesIO
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

BASE = "/projetos/casa/exportar"


def test_planilha_de_medidas(api: TestClient) -> None:
    r = api.get(f"{BASE}/medidas", params={"unidade": "cm"})
    assert r.status_code == 200
    assert "casa-v" in r.headers["content-disposition"]
    assert "Todas as medidas" in load_workbook(BytesIO(r.content)).sheetnames


@pytest.mark.parametrize("comodo", [None, "quarto"])
def test_tudo_num_zip(api: TestClient, comodo: str | None) -> None:
    r = api.get(f"{BASE}/tudo", params={"comodo": comodo} if comodo else {})
    assert r.status_code == 200
    nomes = ZipFile(BytesIO(r.content)).namelist()
    assert {"medidas.xlsx", "projeto.json", "desenhos.pdf"} <= set(nomes)
    assert "desenhos-dxf/terreo/quarto/planta.dxf" in nomes
    # a planta do andar e a tinta são da casa toda
    assert ("desenhos-dxf/terreo/planta.dxf" in nomes) == (comodo is None)
    assert ("tinta-terreo.xlsx" in nomes) == (comodo is None)


def test_pdf_e_dxf(api: TestClient) -> None:
    pdf = api.get(f"{BASE}/pdf", params={"comodo": "quarto"})
    dxf = ZipFile(BytesIO(api.get(f"{BASE}/dxf", params={"comodo": "quarto"}).content))
    assert pdf.content.startswith(b"%PDF")
    paginas = pdf.content.count(b"/Type /Page") - pdf.content.count(b"/Type /Pages")
    assert paginas == len(dxf.namelist()) > 3


def test_json_do_comodo(api: TestClient) -> None:
    d = json.loads(api.get(f"{BASE}/json", params={"comodo": "quarto"}).content)
    assert list(d["comodos"]) == ["quarto"]
    assert [c["id"] for c in d["projeto"]["pavimentos"][0]["comodos"]] == ["quarto"]


def test_comodo_ou_formato_que_nao_existe(api: TestClient) -> None:
    assert api.get(f"{BASE}/pdf", params={"comodo": "nada"}).status_code == 404
    assert api.get(f"{BASE}/outro").status_code == 422


def test_paredes_vistas_de_frente(api: TestClient) -> None:
    r = api.get("/projetos/casa/comodos/quarto/elevacoes")
    assert r.status_code == 200
    assert {e["lado"] for e in r.json()} == {"frente", "fundo", "esquerda", "direita"}
    assert all(e["formas"] and e["cotas"] for e in r.json())
    assert api.get("/projetos/casa/comodos/nada/elevacoes").status_code == 404
