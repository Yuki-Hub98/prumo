"""Meus modelos de porta e janela: guardar, listar, pôr em outra parede e apagar."""

from fastapi.testclient import TestClient

PAV = "/projetos/casa/pavimentos/terreo"
LUGAR = {"valor": 300, "origem": "projeto"}


def test_porta_vira_modelo_e_volta_em_outra_parede(api: TestClient) -> None:
    r = api.patch(
        f"{PAV}/aberturas/porta-banheiro", params={"versao": 1},
        json={"folha": "pivotante", "pivo": {"valor": 150, "origem": "projeto"},
              "guarnicao": {"valor": 50, "origem": "projeto"}},
    )  # fmt: skip
    assert r.status_code == 200, r.text
    r = api.post(
        "/modelos-aberturas",
        json={"projeto": "casa", "pavimento": "terreo", "abertura": "porta-banheiro",
              "nome": "Pivotante do banho"},
    )  # fmt: skip
    assert r.status_code == 201, r.text
    m = r.json()
    assert (m["codigo"], m["tipo"], m["largura"], m["folha"]) == (
        "pivotante-do-banho", "porta", 700, "pivotante"
    )  # fmt: skip
    assert "Pivotante" in m["descricao"] and "guarnição 50 mm" in m["descricao"]
    assert m["estimadas"] > 0  # as medidas da porta da casa são chute: o modelo diz isso

    # pôr na parede p2 (quarto / externo): só o lugar vem no pedido
    r = api.post(
        f"{PAV}/aberturas/de-modelo", params={"versao": 2},
        json={"modelo": "pivotante-do-banho", "id": "porta-9", "parede": "p2",
              "distancia_inicio": LUGAR, "de": "quarto", "para": "externo"},
    )  # fmt: skip
    assert r.status_code == 200, r.text
    proj = api.get("/projetos/casa").json()
    proj = proj.get("projeto", proj)
    nova = next(a for a in proj["pavimentos"][0]["aberturas"] if a["id"] == "porta-9")
    assert (nova["parede"], nova["folha"], nova["abre_para"]) == ("p2", "pivotante", "externo")
    assert nova["guarnicao"]["valor"] == 50 and nova["distancia_inicio"]["valor"] == 300

    # mesmo nome: código não repete; lista; apagar
    r2 = api.post(
        "/modelos-aberturas",
        json={"projeto": "casa", "pavimento": "terreo", "abertura": "janela-quarto",
              "nome": "Pivotante do banho"},
    )  # fmt: skip
    assert r2.json()["codigo"] == "pivotante-do-banho-2" and r2.json()["tipo"] == "janela"
    lista = [(x["tipo"], x["codigo"]) for x in api.get("/modelos-aberturas").json()]
    assert lista == [("janela", "pivotante-do-banho-2"), ("porta", "pivotante-do-banho")]
    assert api.delete("/modelos-aberturas/pivotante-do-banho-2").status_code == 204
    assert api.delete("/modelos-aberturas/pivotante-do-banho-2").status_code == 404


def test_erros(api: TestClient) -> None:
    corpo = {"projeto": "casa", "pavimento": "terreo", "abertura": "nao-tem", "nome": "x"}
    assert api.post("/modelos-aberturas", json=corpo).status_code == 404
    assert api.post("/modelos-aberturas", json={**corpo, "pavimento": "x"}).status_code == 404
    r = api.post(
        f"{PAV}/aberturas/de-modelo", params={"versao": 1},
        json={"modelo": "nao-tem", "id": "j9", "parede": "p1", "distancia_inicio": LUGAR},
    )  # fmt: skip
    assert r.status_code == 404
