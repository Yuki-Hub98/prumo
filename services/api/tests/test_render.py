"""API da fila de render (fila falsa: sem Redis nem Blender)."""

from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from interiores_banco import renders
from interiores_banco.conexao import sessao

URL = "/projetos/casa/comodos/quarto/renders"


def test_pedir_acompanhar_e_baixar(api: TestClient, fila: Any, engine: Any, tmp_path: Path) -> None:
    r = api.post(URL, json={"qualidade": "rascunho"})
    assert r.status_code == 202, r.text
    info = r.json()
    assert (info["status"], info["variacao"], info["qualidade"]) == ("na_fila", "base", "rascunho")
    assert info["estimativa_s"] and info["restante_s"] == info["estimativa_s"]
    assert fila.ids == [info["id"]]
    assert api.post(URL, json={"qualidade": "rascunho"}).json()["id"] == info["id"]  # mesmo pedido
    assert fila.ids == [info["id"]]  # não enfileira de novo

    rid = info["id"]
    assert api.get(f"/renders/{rid}/imagens/render-perspectiva.png").status_code == 404
    with sessao(engine) as s:  # o worker faria isto
        pedido = renders.obter(s, rid)
        renders.comecar(s, pedido)
        renders.andar(s, pedido, 0.5, 2, 3.0)
    rodando = api.get(f"/renders/{rid}").json()
    assert rodando["status"] == "rodando" and rodando["imagem_atual"] == 2
    assert rodando["restante_s"] is not None and rodando["decorrido_s"] is not None

    png = tmp_path / "render-perspectiva.png"
    png.write_bytes(b"\x89PNG")
    (tmp_path / "q.glb").write_bytes(b"glTF")
    with sessao(engine) as s:
        renders.concluir(s, renders.obter(s, rid), str(tmp_path), [png.name, "q.glb"], 9.5, False)
    pronto = api.get(f"/renders/{rid}").json()
    assert pronto["status"] == "pronto" and pronto["duracao_s"] == 9.5
    assert pronto["imagens_url"] == [f"/renders/{rid}/imagens/render-perspectiva.png"]
    assert pronto["modelo_url"] == f"/renders/{rid}/modelo"
    glb = api.get(pronto["modelo_url"])
    assert glb.status_code == 200 and glb.headers["content-type"] == "model/gltf-binary"
    assert rodando["modelo_url"] is None  # só depois de pronto
    img = api.get(pronto["imagens_url"][0])
    assert img.status_code == 200 and img.headers["content-type"] == "image/png"
    assert api.get(f"/renders/{rid}/imagens/..%2F..%2Fsegredo").status_code == 404
    assert api.get(f"/renders/{rid}/imagens/q.glb").status_code == 404  # só as imagens
    assert [x["id"] for x in api.get("/projetos/casa/renders").json()] == [rid]


def test_recusas(api: TestClient) -> None:
    assert api.post(URL, json={"variacao": "nao-existe"}).status_code == 404
    assert api.post(URL, json={"qualidade": "ultra"}).status_code == 422
    assert api.post("/projetos/casa/comodos/cozinha/renders", json={}).status_code == 404
    assert api.get("/renders/999").status_code == 404
    assert api.get("/renders/999/modelo").status_code == 404


def test_estimativas(api: TestClient) -> None:
    e = api.get("/renders/estimativas").json()
    assert e["final"] == 119.0 and 0 < e["rascunho"] < e["final"]  # sem histórico


def test_vistas(api: TestClient, fila: Any) -> None:
    vs = api.get("/projetos/casa/comodos/quarto/vistas").json()
    nomes = [v["nome"] for v in vs]
    assert {"perspectiva", "porta", "cama", "superior"} <= set(nomes) and "canto-1" in nomes
    r = api.post(URL, json={"qualidade": "rascunho", "vistas": ["cama", "porta", "cama"]})
    assert r.status_code == 202, r.text
    info = r.json()
    assert info["vistas"] == ["cama", "porta"] and info["imagens"] == 2
    outro = api.post(URL, json={"qualidade": "rascunho", "vistas": ["cama"]}).json()
    assert outro["id"] != info["id"]  # vistas diferentes: outro pedido
    assert api.post(URL, json={"vistas": ["janela-magica"]}).status_code == 422
    assert api.post(URL, json={"vistas": []}).status_code == 422
    assert api.get("/projetos/casa/comodos/banheiro/vistas").status_code == 200
    um, tres = (api.get("/renders/estimativas", params={"imagens": n}).json() for n in (1, 3))
    assert um["final"] < tres["final"]


def test_render_do_pavimento(api: TestClient, fila: Any) -> None:
    url = "/projetos/casa/pavimentos/terreo/renders"
    r = api.post(url, json={})
    assert r.status_code == 202, r.text
    info = r.json()
    assert (info["escopo"], info["comodo"], info["vistas"]) == (
        "pavimento",
        "terreo",
        ["perspectiva", "superior"],
    )
    assert fila.ids == [info["id"]]
    assert api.post(url, json={}).json()["id"] == info["id"]  # mesmo pedido, não repete
    # listagens separadas: o pavimento não aparece como cômodo e vice-versa
    assert [x["id"] for x in api.get("/projetos/casa/renders?pavimento=terreo").json()] == [
        info["id"]
    ]
    assert api.get("/projetos/casa/renders?comodo=terreo").json() == []
    quarto = api.post(URL, json={}).json()
    assert quarto["escopo"] == "comodo"
    assert [x["id"] for x in api.get("/projetos/casa/renders?pavimento=terreo").json()] == [
        info["id"]
    ]


def test_recusas_do_pavimento(api: TestClient) -> None:
    assert api.post("/projetos/casa/pavimentos/superior/renders", json={}).status_code == 404
    url = "/projetos/casa/pavimentos/terreo/renders"
    assert api.post(url, json={"vistas": ["cama"]}).status_code == 422
    assert api.post(url, json={"qualidade": "ultra"}).status_code == 422


def test_cena_3d_ao_vivo(api: TestClient) -> None:
    """A cena do visor muda junto com o projeto (sem render): móvel movido sai na posição nova."""
    r = api.get("/projetos/casa/comodos/quarto/cena")
    assert r.status_code == 200, r.text
    cena = r.json()
    nomes = {p["nome"] for p in cena["prismas"]} | {c["nome"] for c in cena["caixas"]}
    assert {"piso", "teto"} <= nomes and any(n.startswith("cama-") for n in nomes)
    teto = next(p for p in cena["prismas"] if p["nome"] == "teto")
    assert teto["oculto_em"] == ["superior"]
    cama = next(c for c in cena["caixas"] if c["nome"] == "cama-cabeceira")
    assert cama["extras"] == {"movel": "cama", "parte": "cabeceira"}

    antes = cama["centro"]
    v = cena["versao"]
    api.post("/projetos/casa/comodos/quarto/moveis/cama/mover", params={"versao": v},
             json={"centro": [1000, 1300]})  # fmt: skip
    depois = api.get("/projetos/casa/comodos/quarto/cena").json()
    assert depois["versao"] == v + 1
    nova = next(c for c in depois["caixas"] if c["nome"] == "cama-cabeceira")["centro"]
    assert nova != antes

    pav = api.get("/projetos/casa/pavimentos/terreo/cena").json()
    assert {"piso-quarto", "piso-banheiro"} <= {p["nome"] for p in pav["prismas"]}
    assert api.get("/projetos/casa/comodos/cozinha/cena").status_code == 404
    assert api.get("/projetos/casa/pavimentos/superior/cena").status_code == 404


def test_apagar_render(api: TestClient, fila: Any, engine: Any, tmp_path: Path) -> None:
    """Some da lista; o arquivo que outro render da mesma pasta mostra fica no disco."""
    pasta = tmp_path / "base" / "rascunho"
    pasta.mkdir(parents=True)
    ids = []
    for vistas in (["perspectiva"], ["perspectiva", "superior"]):
        rid = api.post(URL, json={"qualidade": "rascunho", "vistas": vistas}).json()["id"]
        ids.append(rid)
        assert api.delete(f"/renders/{rid}").status_code == 422  # na fila: espere terminar
        nomes = [*(f"render-{v}.png" for v in vistas), "quarto.glb"]
        for n in [*nomes, "render.json", "cena.json"]:
            (pasta / n).write_bytes(b"x")
        with sessao(engine) as s:
            r = renders.obter(s, rid)
            renders.comecar(s, r)
            renders.concluir(s, r, str(pasta), nomes, 9.5, False)
    antigo, novo = ids

    assert api.delete(f"/renders/{novo}").status_code == 204
    assert [x["id"] for x in api.get("/projetos/casa/renders").json()] == [antigo]
    assert api.get(f"/renders/{novo}").status_code == 404
    assert api.delete(f"/renders/{novo}").status_code == 404
    # o antigo ainda mostra a perspectiva e o modelo; a superior era só do novo
    assert sorted(p.name for p in pasta.iterdir()) == [
        "cena.json", "quarto.glb", "render-perspectiva.png", "render.json"
    ]  # fmt: skip
    assert api.get(f"/renders/{antigo}/imagens/render-perspectiva.png").status_code == 200

    assert api.delete(f"/renders/{antigo}").status_code == 204
    assert not pasta.exists()  # nada mais aponta para a pasta: cache e pasta vazia saem
    assert api.get("/projetos/casa/renders").json() == []
    assert api.get("/renders/estimativas").json()["rascunho"] == 9.5  # histórico mantido


def test_apagar_todas_do_comodo(api: TestClient, fila: Any, engine: Any, tmp_path: Path) -> None:
    """Apaga as de todas as variações do cômodo; o que está na fila fica."""
    feitos = []
    for qualidade, vistas in (("rascunho", ["perspectiva"]), ("final", ["superior"])):
        pasta = tmp_path / qualidade
        pasta.mkdir()
        rid = api.post(URL, json={"qualidade": qualidade, "vistas": vistas}).json()["id"]
        nomes = [f"render-{v}.png" for v in vistas]
        for n in [*nomes, "render.json"]:
            (pasta / n).write_bytes(b"x")
        with sessao(engine) as s:
            r = renders.obter(s, rid)
            renders.comecar(s, r)
            renders.concluir(s, r, str(pasta), nomes, 9.5, False)
        feitos.append(pasta)
    na_fila = api.post(URL, json={"qualidade": "rascunho", "vistas": ["superior"]}).json()["id"]

    r = api.delete(URL)
    assert r.status_code == 200, r.text
    assert r.json() == {"apagados": 2, "em_andamento": 1}
    assert [x["id"] for x in api.get("/projetos/casa/renders").json()] == [na_fila]
    assert not any(p.exists() for p in feitos)
    assert api.delete("/projetos/nao-existe/comodos/quarto/renders").status_code == 404


def test_decorar(api: TestClient, fila: Any) -> None:
    """Decoração ligada por padrão; com e sem são pedidos diferentes na fila."""
    com = api.post(URL, json={"qualidade": "rascunho"}).json()
    sem = api.post(URL, json={"qualidade": "rascunho", "decorar": False}).json()
    assert com["decorar"] is True and sem["decorar"] is False
    assert com["id"] != sem["id"] and fila.ids == [com["id"], sem["id"]]


def test_cancelar_render(api: TestClient, fila: Any, engine: Any) -> None:
    """Na fila ou rodando: cancela (some do que conta como ativo e dá para apagar)."""
    rid = api.post(URL, json={"qualidade": "rascunho"}).json()["id"]
    r = api.post(f"/renders/{rid}/cancelar")
    assert r.status_code == 200 and r.json()["status"] == "cancelado"
    assert api.post(f"/renders/{rid}/cancelar").status_code == 422  # já cancelado
    assert api.delete(f"/renders/{rid}").status_code == 204  # cancelado pode sair da lista
    assert api.post("/renders/999999/cancelar").status_code == 404

    rid = api.post(URL, json={"qualidade": "rascunho"}).json()["id"]
    with sessao(engine) as s:
        renders.comecar(s, renders.obter(s, rid))  # rodando
    assert api.post(f"/renders/{rid}/cancelar").json()["status"] == "cancelado"
    # pedir de novo o mesmo render cria um pedido novo (o cancelado não conta como "igual")
    assert api.post(URL, json={"qualidade": "rascunho"}).json()["id"] != rid


def test_cena_3d_com_madeira_inteira(api: TestClient) -> None:
    """Pá de ventilador (e lenha da churrasqueira) usam madeira sem frestas: o visor recebe a
    opção ``tabuas`` em vez de recusar a cena inteira."""
    r = api.post("/projetos/casa/comodos/quarto/moveis", params={"versao": 1},
                 json={"tipo": "ventilador_teto", "centro": [1750, 2400]})  # fmt: skip
    assert r.status_code == 200, r.text
    r = api.get("/projetos/casa/comodos/quarto/cena")
    assert r.status_code == 200, r.text
    assert any(m["tabuas"] is False for m in r.json()["materiais"].values())
