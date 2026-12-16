"""Login, níveis, módulos, planos e projetos divididos: o que cada conta consegue fazer."""

from collections.abc import Callable, Iterator
from typing import Any

import pytest
from fastapi.routing import APIRoute, iter_route_contexts
from fastapi.testclient import TestClient

from interiores_api.permissoes import regra_da_rota

SENHA = "senha-nova-123"
Cliente = Callable[..., TestClient]


@pytest.fixture
def outra(api: TestClient) -> Iterator[Cliente]:
    """Cria uma conta e devolve um navegador já dentro dela, com a senha trocada."""

    def criar(login: str, nivel: str = "editor", plano: str = "gratis") -> TestClient:
        r = api.post("/contas", json={"login": login, "nivel": nivel, "plano": plano})
        assert r.status_code == 201, r.text
        provisoria = r.json()["senha"]
        c = TestClient(api.app)  # mesmo servidor, outro navegador (sem os cookies da dona)
        assert c.post("/sessao", json={"login": login, "senha": provisoria}).status_code == 200
        r = c.post("/sessao/senha", json={"atual": provisoria, "nova": SENHA})
        assert r.status_code == 200, r.text
        return c

    yield criar


def erro(r: Any) -> tuple[int, str]:
    return r.status_code, r.json()["erro"]


def versao(c: TestClient, codigo: str = "casa") -> dict[str, int]:
    return {"versao": c.get(f"/projetos/{codigo}").json()["versao"]}


def test_toda_rota_tem_regra(api: TestClient) -> None:
    livres = {"/saude"}
    vistas = 0
    for r in iter_route_contexts(api.app.routes):  # type: ignore[attr-defined]
        if not isinstance(r.original_route, APIRoute) or r.path in livres:
            continue
        for metodo in r.methods or ():
            assert regra_da_rota(metodo, r.path or "") is not None, f"{metodo} {r.path} sem regra"
            vistas += 1
    assert vistas > 80


def test_sem_login_nada_abre(api: TestClient) -> None:
    c = TestClient(api.app)
    assert c.get("/sessao").json() == {"conta": None, "sem_contas": False}
    for caminho in ("/projetos", "/projetos/casa", "/contas", "/renders/1", "/preferencias"):
        assert erro(c.get(caminho)) == (401, "entrar")
    assert c.get("/saude").status_code == 200


def test_senha_errada_conta_e_espera(api: TestClient) -> None:
    c = TestClient(api.app)
    certa = {"login": "dona", "senha": "prumo-de-teste"}
    for _ in range(5):
        assert erro(c.post("/sessao", json={**certa, "senha": "errada"})) == (401, "senha")
    # agora nem a certa entra; quem já estava dentro continua
    assert erro(c.post("/sessao", json=certa)) == (401, "senha")
    assert api.get("/projetos").status_code == 200
    # conta que não existe responde igual
    assert erro(c.post("/sessao", json={"login": "ninguem", "senha": "x"})) == (401, "senha")


def test_cookie_fora_do_alcance_da_pagina(api: TestClient) -> None:
    r = TestClient(api.app).post("/sessao", json={"login": "dona", "senha": "prumo-de-teste"})
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie


def test_pedido_de_outro_site_e_recusado(api: TestClient) -> None:
    novo = {"codigo": "x", "imovel": "casa", "pavimento": {}}
    r = api.post("/projetos", json=novo, headers={"Origin": "https://outro.exemplo"})
    assert erro(r) == (403, "origem")


def test_senha_provisoria_so_deixa_trocar(api: TestClient) -> None:
    senha = api.post("/contas", json={"login": "Ana"}).json()["senha"]
    c = TestClient(api.app)
    assert c.post("/sessao", json={"login": "ana", "senha": senha}).json()["trocar_senha"]
    assert erro(c.get("/projetos")) == (403, "trocar_senha")
    curta = {"atual": senha, "nova": "curta"}
    assert c.post("/sessao/senha", json=curta).status_code == 422
    assert c.post("/sessao/senha", json={"atual": senha, "nova": SENHA}).status_code == 200
    assert c.get("/projetos").json() == []


def test_projeto_dos_outros_nao_aparece_nem_para_o_admin(api: TestClient, outra: Cliente) -> None:
    ana = outra("ana")
    assert ana.get("/projetos").json() == []
    assert ana.get("/projetos/casa").status_code == 404
    assert ana.get("/projetos/casa").json() == ana.get("/projetos/nao-existe").json() | {
        "mensagem": "projeto 'casa' não está no banco"
    }
    medida = {"valor": 2600, "origem": "estimada"}
    novo = {"codigo": "ape", "imovel": "apartamento", "pavimento": {"pe_direito": medida}}
    assert ana.post("/projetos", json=novo).status_code == 201
    assert [p["codigo"] for p in ana.get("/projetos").json()] == ["ape"]
    assert [p["codigo"] for p in api.get("/projetos").json()] == ["casa"]
    assert api.get("/projetos/ape").status_code == 404
    # o projeto que vem no corpo do pedido também é conferido
    api.patch("/contas/ana", json={"plano": "premium"})
    quer = {"projeto": "casa", "comodo": "quarto", "movel": "cama", "nome": "Copiada"}
    assert ana.post("/modelos-proprios", json=quer).status_code == 404


def test_dividir_projeto_para_ver_e_para_editar(api: TestClient, outra: Cliente) -> None:
    ana = outra("ana")
    url = "/projetos/casa/pessoas"
    assert api.put(f"{url}/ana", json={"pode_editar": False}).json() == [
        {"login": "ana", "nome": "ana", "pode_editar": False}
    ]
    [p] = ana.get("/projetos").json()
    assert (p["acesso"], p["dono"]) == ("leitura", "Dona da Casa")
    muda = {"endereco_apelido": "Da Ana"}
    r = ana.patch("/projetos/casa/imovel", params=versao(ana), json=muda)
    assert erro(r) == (403, "nivel")

    api.put(f"{url}/ana", json={"pode_editar": True})
    r = ana.patch("/projetos/casa/imovel", params=versao(ana), json=muda)
    assert r.status_code == 200
    # convidar, renomear e apagar seguem sendo do dono
    assert erro(ana.get(url)) == (403, "nivel")
    r = ana.delete("/projetos/casa", params={**versao(ana), "confirmar": "casa"})
    assert erro(r) == (403, "nivel")

    assert api.delete(f"{url}/ana").json() == []
    assert ana.get("/projetos/casa").status_code == 404


def test_leitor_so_olha(api: TestClient, outra: Cliente) -> None:
    leo = outra("leo", nivel="leitor", plano="premium")
    api.put("/projetos/casa/pessoas/leo", json={"pode_editar": True})
    assert leo.get("/projetos/casa/comodos/quarto/cena").status_code == 200
    r = leo.patch("/projetos/casa/imovel", params=versao(leo), json={"tipo": "casa"})
    assert erro(r) == (403, "nivel")
    r = leo.post("/projetos", json={"codigo": "x", "imovel": "casa", "pavimento": {}})
    assert erro(r) == (403, "nivel")
    assert leo.patch("/preferencias", json={"unidade": "m"}).json() == {"unidade": "m"}
    assert api.get("/preferencias").json() == {"unidade": "cm"}  # cada um com a sua


def test_plano_modulo_liberado_e_bloqueado(api: TestClient, outra: Cliente) -> None:
    ana = outra("ana")
    api.put("/projetos/casa/pessoas/ana", json={"pode_editar": True})
    tinta = "/projetos/casa/pavimentos/terreo/tinta"
    assert erro(ana.get(tinta)) == (403, "modulo")
    api.patch("/contas/ana", json={"liberados": ["acabamentos"]})
    assert ana.get(tinta).status_code == 200  # vale na hora, sem entrar de novo
    api.patch("/contas/ana", json={"bloqueados": ["acabamentos"]})
    assert erro(ana.get(tinta)) == (403, "modulo")
    assert api.patch("/contas/ana", json={"liberados": ["xis"]}).status_code == 422

    # o forro chega pela rota do cômodo, mas é do módulo de acabamentos
    forro = {"campos": {"forro": {"tipo": "gesso"}}}
    url = "/projetos/casa/pavimentos/terreo/comodos/quarto"
    assert erro(ana.patch(url, params=versao(ana), json=forro)) == (403, "modulo")
    r = ana.patch(url, params=versao(ana), json={"campos": {"nome": "Quarto novo"}})
    assert r.status_code == 200

    # o admin muda o que o módulo contém
    r = api.put("/contas/modulos/essencial", json={"nome": "Essencial", "itens": ["tinta"]})
    assert r.status_code == 200
    assert ana.get(tinta).status_code == 200
    assert erro(ana.get("/projetos/casa/comodos/quarto/cena")) == (403, "modulo")
    r = api.put("/contas/modulos/essencial", json={"nome": "E", "itens": ["voar"]})
    assert r.status_code == 422


def test_planos_do_admin(api: TestClient, outra: Cliente) -> None:
    outra("ana", plano="pro")
    r = api.put("/contas/planos/obra", json={"nome": "Obra", "itens": ["estruturas", "ia"]})
    assert [p["codigo"] for p in r.json()["planos"]] == ["gratis", "pro", "premium", "obra"]
    assert api.delete("/contas/planos/pro").status_code == 422  # a Ana usa
    assert api.patch("/contas/ana", json={"plano": "obra"}).json()["plano"] == "obra"
    assert api.delete("/contas/planos/pro").status_code == 200
    r = api.delete("/contas/modulos/ia").json()  # sai dos planos também
    assert next(p for p in r["planos"] if p["codigo"] == "obra")["itens"] == ["estruturas"]
    assert api.put("/contas/planos/Com Espaço", json={"nome": "x", "itens": []}).status_code == 422


def test_so_admin_gerencia_e_sempre_sobra_um(api: TestClient, outra: Cliente) -> None:
    ana = outra("ana")
    assert erro(ana.get("/contas")) == (403, "nivel")
    assert erro(ana.patch("/contas/ana", json={"nivel": "admin"})) == (403, "nivel")
    assert api.patch("/contas/dona", json={"nivel": "leitor"}).status_code == 422
    assert api.patch("/contas/dona", json={"ativo": False}).status_code == 422
    assert api.delete("/contas/dona", params={"confirmar": "dona"}).status_code == 422
    assert api.post("/contas", json={"login": "ana"}).status_code == 422  # repetida


def test_desativar_derruba_na_hora_e_apagar_so_sem_projetos(
    api: TestClient, outra: Cliente
) -> None:
    ana = outra("ana")
    assert api.patch("/contas/ana", json={"ativo": False}).json()["ativo"] is False
    assert erro(ana.get("/projetos")) == (401, "entrar")
    assert erro(ana.post("/sessao", json={"login": "ana", "senha": SENHA})) == (401, "senha")
    assert api.delete("/contas/ana", params={"confirmar": "ana"}).status_code == 204
    assert [c["login"] for c in api.get("/contas").json()] == ["dona"]


def test_senha_nova_do_admin_e_sair(api: TestClient, outra: Cliente) -> None:
    ana = outra("ana")
    nova = api.post("/contas/ana/senha").json()["senha"]
    assert erro(ana.get("/projetos")) == (401, "entrar")
    ana.post("/sessao", json={"login": "ana", "senha": nova})
    ana.post("/sessao/senha", json={"atual": nova, "nova": SENHA})
    assert ana.get("/projetos").status_code == 200
    assert ana.delete("/sessao").status_code == 204
    assert erro(ana.get("/projetos")) == (401, "entrar")


def test_modelos_sao_de_cada_um(api: TestClient, outra: Cliente) -> None:
    ana = outra("ana", plano="premium")
    api.put("/projetos/casa/pessoas/ana", json={"pode_editar": False})
    movel = api.get("/projetos/casa").json()["comodos"]["quarto"]["moveis"][0]["id"]
    quer = {"projeto": "casa", "comodo": "quarto", "movel": movel, "nome": "Cama"}
    assert api.post("/modelos-proprios", json=quer).json()["codigo"] == "cama"
    assert ana.get("/modelos-proprios").json() == []
    assert ana.delete("/modelos-proprios/cama").status_code == 404
    assert ana.post("/modelos-proprios", json=quer).json()["codigo"] == "cama"  # mesmo nome, dela
