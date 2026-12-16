"""Cena do render (sem Blender): geometria, materiais, câmeras e aviso."""

import json
import math
import shutil
from pathlib import Path
from typing import Any

import pytest
from shapely import LineString, Point, Polygon, box
from shapely.affinity import rotate
from shapely.ops import unary_union

from interiores_core import catalogo, geometria, sala_planejada
from interiores_core.carregar import carregar
from interiores_core.modelo import Movel
from interiores_core.partes import parte_da_peca, partes_do_movel
from interiores_render.cena import (
    ALTURA_CAMERA,
    AVISO_OBRA,
    CORTE_SUPERIOR,
    montar_cena,
    montar_cena_casa,
    montar_cena_pavimento,
    vistas_do_comodo,
)

DADOS = Path(__file__).resolve().parents[2] / "core" / "tests" / "dados" / "casa"


@pytest.fixture
def copia(tmp_path: Path) -> Path:
    destino = tmp_path / "casa"
    shutil.copytree(DADOS, destino)
    return destino


@pytest.fixture
def cena() -> dict[str, Any]:
    return montar_cena(carregar(DADOS), "quarto")


def _nomes(itens: list[dict[str, Any]]) -> set[str]:
    return {i["nome"] for i in itens}


def test_arquitetura(cena: dict[str, Any]) -> None:
    nomes = _nomes(cena["prismas"])
    assert {
        "piso",
        "teto",
        "vidro-janela-quarto",
        "peitoril-janela-quarto",
        "verga-janela-quarto",
        "verga-porta-quarto",
        "verga-porta-banheiro",
    } <= nomes
    teto = next(p for p in cena["prismas"] if p["nome"] == "teto")
    assert teto["oculto_em"] == ["superior"] and teto["z0"] == 2600
    peitoril = next(p for p in cena["prismas"] if p["nome"] == "peitoril-janela-quarto")
    assert (peitoril["z0"], peitoril["z1"]) == (0, 1000)
    assert any(n.startswith("rodape-") for n in nomes)


def test_paredes_sem_sobreposicao(cena: dict[str, Any]) -> None:
    """Nas quinas as paredes não se sobrepõem (no render as faces coincidentes saem pretas)."""
    for vista in [c["nome"] for c in cena["cameras"]]:  # em cada vista, o que aparece nela
        paredes = [
            Polygon(p["contorno"])
            for p in cena["prismas"]
            if p["nome"].startswith("parede-") and vista not in p.get("oculto_em", [])
        ]
        assert sum(p.area for p in paredes) == pytest.approx(unary_union(paredes).area, rel=1e-6)


def test_vista_de_cima_corta_as_paredes_da_frente(cena: dict[str, Any]) -> None:
    """De cima (de um canto), as paredes do lado da câmera viram tocos baixos só nessa vista;
    nas outras, a parede inteira e nada de toco."""
    cam = next(c for c in cena["cameras"] if c["nome"] == "superior")
    tocos = [p for p in cena["prismas"] if "-corte-" in p["nome"]]
    assert tocos and all(p["z1"] == CORTE_SUPERIOR for p in tocos)
    assert all("perspectiva" in p["oculto_em"] and "superior" not in p["oculto_em"] for p in tocos)
    cortadas = {p["nome"].split("-corte-")[0] for p in tocos}
    quarto = carregar(DADOS).projeto.pavimentos[0].comodo("quarto")
    assert quarto is not None
    do_quarto = {f"parede-{pid}" for pid in quarto.paredes}  # as do vizinho são arredores
    inteiras = [
        p for p in cena["prismas"]
        if p["nome"].startswith("parede-") and "-corte-" not in p["nome"]
        and p["nome"].rsplit("-", 1)[0] in do_quarto
    ]  # fmt: skip
    for p in inteiras:
        nome = p["nome"].rsplit("-", 1)[0]
        assert ("superior" in p.get("oculto_em", [])) == (nome in cortadas)
    # as cortadas estão do lado da câmera (x ou y menor que o centro, câmera no canto -x/-y)
    assert cam["posicao"][0] < cam["alvo"][0] and cam["posicao"][1] < cam["alvo"][1]
    assert len(cortadas) < len({p["nome"].rsplit("-", 1)[0] for p in inteiras})


def test_moveis_e_porta(cena: dict[str, Any]) -> None:
    nomes = _nomes(cena["caixas"])
    assert {
        "cama-base",
        "cama-colchao",
        "cama-cabeceira",
        "cama-travesseiro0",
        "cama-travesseiro1",
        "guarda-roupa-corpo",
    } <= nomes
    assert "porta-porta-quarto" in nomes  # abre para o quarto: folha aberta aparece
    # abre para o banheiro: só aparece pela porta (o banheiro vizinho), nunca de cima
    banheiro = next(c for c in cena["caixas"] if c["nome"] == "porta-porta-banheiro")
    assert "superior" in banheiro["oculto_em"]
    folha = next(c for c in cena["caixas"] if c["nome"] == "porta-porta-quarto")
    assert folha["tamanho"] == [800, 35, 2100] and folha["centro"][2] == 1050


def test_cameras(cena: dict[str, Any]) -> None:
    carregado = carregar(DADOS)
    pav = carregado.projeto.pavimentos[0]
    quarto = pav.comodo("quarto")
    assert quarto is not None
    util = geometria.poligono_util(pav, quarto)
    perspectiva, superior = cena["cameras"]
    x, y, z = perspectiva["posicao"]
    assert util is not None and util.contains(Point(x, y)) and z == ALTURA_CAMERA
    assert perspectiva["alvo"][2] == z and perspectiva["deslocamento"] < 0  # nivelada
    for m in carregado.dados_comodos["quarto"].moveis:
        assert geometria.poligono_movel(m).distance(Point(x, y)) >= 150
    assert superior["tipo"] == "ortografica" and superior["posicao"][2] > 2600


def test_vistas_nao_saem_tapadas_por_movel_alto() -> None:
    """Nenhuma foto começa colada num guarda-roupa ou estante (lateral ocupando o quadro)."""
    carregado = carregar(DADOS)
    nomes = tuple(v["nome"] for v in vistas_do_comodo(carregado, "quarto"))
    cena = montar_cena(carregado, "quarto", None, 160, 100, 1, nomes)
    altos = unary_union(
        [
            geometria.poligono_movel(m)
            for m in carregado.dados_comodos["quarto"].moveis
            if m.ocupa_piso and m.altura.valor >= ALTURA_CAMERA
        ]
    )
    for cam in cena["cameras"]:
        if cam["tipo"] != "perspectiva":
            continue
        (x, y, _), (ax, ay, _) = cam["posicao"], cam["alvo"]
        frente = (x + (ax - x) * 0.2, y + (ay - y) * 0.2)  # o centro do quadro, logo à frente
        assert not LineString([(x, y), frente]).intersects(altos), cam["nome"]


def test_aviso_e_cores_padrao(cena: dict[str, Any], copia: Path) -> None:
    assert cena["aviso"].startswith(AVISO_OBRA)
    assert cena["materiais"]["parede"]["cor"] == "#EEEAE3"
    assert cena["materiais"]["vidro"]["vidro"] is True

    def trocar(x: Any) -> Any:
        if isinstance(x, dict):
            return {
                k: ("trena" if k == "origem" and v == "estimada" else trocar(v))
                for k, v in x.items()
            }
        return [trocar(v) for v in x] if isinstance(x, list) else x

    for arq in copia.rglob("*.json"):
        arq.write_text(json.dumps(trocar(json.loads(arq.read_text("utf-8")))), "utf-8")
    assert montar_cena(carregar(copia), "quarto")["aviso"] is None


def test_variacao(copia: Path) -> None:
    pasta = copia / "variacoes" / "quarto"
    pasta.mkdir(parents=True)
    (pasta / "escura.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "comodo": "quarto",
                "cores": {
                    "parede": "#7A8B94",
                    "moveis": {"guarda-roupa": "#2F3B45", "cama": "#3E2C20"},
                },
            }
        ),
        "utf-8",
    )
    cena = montar_cena(carregar(copia), "quarto", "escura")
    assert cena["variacao"] == "escura"
    mats = cena["materiais"]
    assert mats["parede"]["cor"] == "#7A8B94" and mats["piso"]["cor"] == "#B0906F"
    assert mats["movel-guarda-roupa"]["cor"] == "#2F3B45"  # por id
    assert mats["movel-cama"]["cor"] == "#3E2C20"  # por tipo
    with pytest.raises(KeyError, match="não existe"):
        montar_cena(carregar(copia), "quarto", "clara")


def test_parede_de_destaque(copia: Path) -> None:
    pasta = copia / "variacoes" / "quarto"
    pasta.mkdir(parents=True)
    var = {"schema_version": 1, "comodo": "quarto",
           "cores": {"parede": "#EEEEEE", "paredes": {"p2": "#C46B4F"}}}  # fmt: skip
    (pasta / "destaque.json").write_text(json.dumps(var), "utf-8")
    cena = montar_cena(carregar(copia), "quarto", "destaque")
    mats = cena["materiais"]
    assert mats["parede-p2"]["cor"] == "#C46B4F" and mats["parede"]["cor"] == "#EEEEEE"
    por_nome = {p["nome"]: p["material"] for p in cena["prismas"]}
    assert all(m == "parede-p2" for n, m in por_nome.items() if n.startswith("parede-p2-"))
    assert all(m == "parede" for n, m in por_nome.items() if n.startswith("parede-p1-"))


def test_erros() -> None:
    with pytest.raises(KeyError):
        montar_cena(carregar(DADOS), "cozinha")


def test_moveis_com_detalhe(cena: dict[str, Any]) -> None:
    nomes = _nomes(cena["caixas"])
    assert {"cama-edredom", "cama-dobra", "cama-cabeceira", "cama-rodape"} <= nomes
    assert any(n.startswith("guarda-roupa-puxador") for n in nomes)
    assert any(n.startswith("guarda-roupa-folha") for n in nomes)
    edredom = next(c for c in cena["caixas"] if c["nome"] == "cama-edredom")
    assert edredom["chanfro"] > 0 and edredom["material"] == "edredom"
    assert cena["materiais"]["metal"].get("metal") is True


def test_pecas_marcadas_com_parede_e_abertura(cena: dict[str, Any]) -> None:
    """O visor isola uma porta/janela (editar em detalhe) pelos ``extras`` das peças."""
    pecas = cena["prismas"] + cena["caixas"]
    da_janela = {p["nome"] for p in pecas if p.get("extras", {}).get("abertura") == "janela-quarto"}
    assert {"vidro-janela-quarto", "peitoril-janela-quarto", "verga-janela-quarto"} <= da_janela
    assert any(n.startswith("caixilho-janela-quarto") for n in da_janela)
    janela = next(p for p in pecas if p["nome"] == "vidro-janela-quarto")
    parede = janela["extras"]["parede"]
    trecho = [p for p in pecas if p.get("extras", {}).get("parede") == parede]
    assert any(p["nome"].startswith(f"parede-{parede}-") for p in trecho)
    assert any(
        p["nome"].startswith("batente-porta-") for p in pecas if p.get("extras", {}).get("abertura")
    )
    # móveis e piso não levam a marca
    assert not any("parede" in p.get("extras", {}) for p in pecas if p["nome"] == "piso")
    assert not any(
        "abertura" in p.get("extras", {}) for p in pecas if "movel" in p.get("extras", {})
    )


def test_janela_porta_e_luz(cena: dict[str, Any]) -> None:
    nomes = _nomes(cena["caixas"])
    assert {
        "caixilho-janela-quarto-b",
        "caixilho-janela-quarto-m1",
        "soleira-janela-quarto",
    } <= nomes
    assert {"batente-porta-quarto-e", "batente-porta-quarto-t"} <= nomes
    assert any(n.startswith("macaneta-porta-quarto") for n in nomes)
    luz = next(c for c in cena["caixas"] if c["nome"].startswith("luminaria-"))
    assert luz["oculto_em"] == ["superior"]
    assert cena["materiais"]["luminaria"]["emissao"] > 0
    sol = next(lz for lz in cena["luzes"] if lz["tipo"] == "sol")
    assert sol["direcao"][2] < 0 and sol["direcao"][1] > 0  # janela na p1 (y=0): sol entra para +y


def test_texturas(cena: dict[str, Any]) -> None:
    from interiores_core.modelo import Comodo
    from interiores_render.cena import textura_piso

    mats = cena["materiais"]
    assert mats["piso"]["textura"] == "madeira"  # quarto sem acabamento escrito
    assert mats["parede"]["textura"] == "pintura" and mats["edredom"]["textura"] == "tecido"
    assert mats["movel-cama"]["textura"] == "madeira"
    assert "textura" not in mats["movel-guarda-roupa"]  # MDF branco liso

    def comodo(tipo: str, piso: str | None = None) -> Comodo:
        return Comodo(id="x", nome="X", tipo=tipo, paredes=["a", "b", "c"], piso=piso)  # type: ignore[arg-type]

    assert textura_piso(comodo("banheiro")) == "porcelanato"
    assert textura_piso(comodo("quarto", "Porcelanato 60x60")) == "porcelanato"
    assert textura_piso(comodo("cozinha", "vinílico amadeirado")) == "madeira"
    banheiro = montar_cena(carregar(DADOS), "banheiro")["materiais"]["piso"]
    assert banheiro["textura"] == "porcelanato" and banheiro["cor"] == "#D6D1C8"


# ---------------------------------------------------------------- pavimento inteiro


def test_pavimento_junta_os_comodos() -> None:
    c = carregar(DADOS)
    cena = montar_cena_pavimento(c, "terreo")
    pav = c.projeto.pavimentos[0]
    nomes = _nomes(cena["prismas"]) | _nomes(cena["caixas"])
    for comodo in pav.comodos:
        assert {f"piso-{comodo.id}", f"teto-{comodo.id}"} <= nomes
    # nomes únicos: no .glb cada objeto é achado pelo nome
    todos = [i["nome"] for i in cena["prismas"] + cena["caixas"]]
    assert len(todos) == len(set(todos))
    # cada móvel do quarto aparece uma vez, com o cômodo no nome
    assert any(n.startswith("cama") and n.endswith("-quarto") for n in nomes)
    assert cena["modelo"] == "terreo" and cena["comodo"] == "_geral"
    assert cena["aviso"] is not None and cena["aviso"].startswith(AVISO_OBRA)
    assert [cam["nome"] for cam in cena["cameras"]] == ["perspectiva", "superior"]


def test_pavimento_parede_compartilhada_sai_uma_vez() -> None:
    c = carregar(DADOS)
    pav = c.projeto.pavimentos[0]
    cena = montar_cena_pavimento(c, "terreo")
    paredes = [p for p in cena["prismas"] if p["nome"].startswith("parede-")]
    # sem volume sobreposto: a área somada é a da união
    pols = [Polygon(p["contorno"]) for p in paredes]
    assert sum(p.area for p in pols) == pytest.approx(unary_union(pols).area, rel=1e-6)
    ids = {p["nome"].split("-")[1] for p in paredes}
    assert ids == {p.id for p in pav.paredes if geometria.comprimento(p) > 0}


def test_pavimento_teto_some_nas_duas_vistas() -> None:
    cena = montar_cena_pavimento(carregar(DADOS), "terreo")
    tetos = [p for p in cena["prismas"] if p["nome"].startswith("teto-")]
    assert tetos and all(set(p["oculto_em"]) == {"perspectiva", "superior"} for p in tetos)
    luminarias = [cx for cx in cena["caixas"] if cx["nome"].startswith("luminaria-")]
    assert all("perspectiva" in cx["oculto_em"] for cx in luminarias)


def test_pavimento_vista_de_cima_cabe_no_quadro() -> None:
    c = carregar(DADOS)
    cena = montar_cena_pavimento(c, "terreo", largura=1600, altura=1000)
    sup = next(cam for cam in cena["cameras"] if cam["nome"] == "superior")
    pav = c.projeto.pavimentos[0]
    x0, y0, x1, y1 = unary_union([geometria.corpo(p) for p in pav.paredes]).bounds
    assert sup["escala"] >= x1 - x0  # a escala vale na largura do quadro
    assert sup["escala"] * 1000 / 1600 >= y1 - y0


def test_pavimento_inexistente_e_vistas_erradas() -> None:
    c = carregar(DADOS)
    with pytest.raises(KeyError, match="terreo"):
        montar_cena_pavimento(c, "superior")
    with pytest.raises(KeyError, match="porta"):
        montar_cena_pavimento(c, "terreo", vistas=("porta",))


def test_cor_por_parte_do_movel() -> None:
    """Portas e puxadores com cor própria; o corpo fica com a cor do móvel."""
    from interiores_core.modelo import Variacao

    c = carregar(DADOS)
    c.variacoes.setdefault("quarto", {})["partes"] = Variacao.model_validate(
        {"schema_version": 1, "comodo": "quarto", "nome": "Partes",
         "cores": {"moveis": {"guarda-roupa": "#111111"},
                   "pecas": {"guarda-roupa": {"portas": "#fafafa"},
                             "guarda_roupa": {"puxadores": "#c0a060"}}}}
    )  # fmt: skip
    cena = montar_cena(c, "quarto", "partes")
    gr = {cx["nome"]: cx for cx in cena["caixas"] if cx["nome"].startswith("guarda-roupa-")}
    mats = cena["materiais"]
    assert mats[gr["guarda-roupa-corpo"]["material"]]["cor"] == "#111111"
    porta = gr["guarda-roupa-folha0"]
    assert porta["extras"].items() >= {"movel": "guarda-roupa", "parte": "portas"}.items()
    assert porta["material"] == "movel-guarda-roupa@guarda-roupa@portas"
    assert mats[porta["material"]]["cor"] == "#fafafa"
    puxador = mats[gr["guarda-roupa-puxador0"]["material"]]
    assert puxador["cor"] == "#c0a060" and puxador["metal"]  # pelo tipo; segue metal
    assert all("extras" in cx for cx in gr.values())


def test_planejado_no_3d_igual_ao_desenho() -> None:
    """Vão 1 (o da esquerda de quem olha de frente) fica em +x com a frente para +y; nichos
    sem porta aparecem (fundo escuro), gavetas com frente e puxador."""
    from interiores_core.carregar import ProjetoCarregado
    from interiores_core.modelo import DadosComodo

    c = carregar(DADOS)
    dados = c.dados_comodos["quarto"].model_dump(mode="json", exclude_none=True)
    med = {"origem": "projeto"}
    dados["moveis"] = [{
        "id": "gab", "tipo": "sob_medida", "centro": [1500, 1500], "rotacao": 0,
        "largura": {"valor": 1200, **med}, "profundidade": {"valor": 500, **med},
        "altura": {"valor": 800, **med},
        "construcao": {
            "chapa": {"material": "MDF", "espessura": {"valor": 18, **med}},
            "fundo": {"material": "HDF", "espessura": {"valor": 6, **med}},
            "vaos": [{"espacos": [{"tipo": "gaveta"}, {"tipo": "gaveta"}]},
                     {"espacos": [{"tipo": "nicho"}, {"tipo": "nicho"}], "porta": False}],
        },
    }]  # fmt: skip
    novo = ProjetoCarregado(
        pasta=c.pasta, projeto=c.projeto,
        dados_comodos={**c.dados_comodos, "quarto": DadosComodo.model_validate(dados)},
        variacoes={},
    )  # fmt: skip
    cena = montar_cena(novo, "quarto")
    pecas = {cx["nome"]: cx for cx in cena["caixas"] if cx["nome"].startswith("gab-")}
    gavetas = [p for n, p in pecas.items() if n.startswith("gab-gaveta")]
    nichos = [p for n, p in pecas.items() if n.startswith("gab-nicho")]
    assert len(gavetas) == 2 and len(nichos) == 2
    assert all(g["centro"][0] > 1500 for g in gavetas)  # vão 1: esquerda de quem olha = +x
    assert all(n["centro"][0] < 1500 for n in nichos)
    assert any(n.startswith("gab-prateleira") for n in pecas)
    assert sum(n.startswith("gab-puxador") for n in pecas) == 2  # um por gaveta


def test_planejado_com_porta_tem_o_de_dentro() -> None:
    """Atrás da porta de abrir saem gavetas, nichos e prateleiras (marcados ``atras_da_porta``,
    dentro do volume da folha); o puxador da porta leva ``da_porta``: o visor esconde as
    folhas e vê o de dentro (editar em detalhe)."""
    from interiores_core.carregar import ProjetoCarregado
    from interiores_core.modelo import DadosComodo

    c = carregar(DADOS)
    dados = c.dados_comodos["quarto"].model_dump(mode="json", exclude_none=True)
    med = {"origem": "projeto"}
    dados["moveis"] = [{
        "id": "gab", "tipo": "sob_medida", "centro": [1500, 1500], "rotacao": 0,
        "largura": {"valor": 800, **med}, "profundidade": {"valor": 500, **med},
        "altura": {"valor": 800, **med}, "portas": "abrir",
        "construcao": {
            "chapa": {"material": "MDF", "espessura": {"valor": 18, **med}},
            "fundo": {"material": "HDF", "espessura": {"valor": 6, **med}},
            "vaos": [{"espacos": [{"tipo": "gaveta"}, {"tipo": "nicho"}]}],
        },
    }]  # fmt: skip
    novo = ProjetoCarregado(
        pasta=c.pasta, projeto=c.projeto,
        dados_comodos={**c.dados_comodos, "quarto": DadosComodo.model_validate(dados)},
        variacoes={},
    )  # fmt: skip
    pecas = {
        cx["nome"]: cx
        for cx in montar_cena(novo, "quarto")["caixas"]
        if cx["nome"].startswith("gab-")
    }
    dentro = {n for n, p in pecas.items() if p["extras"].get("atras_da_porta")}
    assert dentro == {"gab-gaveta0", "gab-nicho0", "gab-prateleira0"}
    porta = next(p for n, p in pecas.items() if n.startswith("gab-porta"))
    # a gaveta de dentro não passa da frente da folha
    frente = lambda p: p["centro"][1] + p["tamanho"][1] / 2  # noqa: E731
    assert frente(pecas["gab-gaveta0"]) < frente(porta)
    puxadores = [p for n, p in pecas.items() if n.startswith("gab-puxador")]
    # duas folhas (800 mm), um puxador em cada; a gaveta interna não tem
    assert len(puxadores) == 2 and all(p["extras"]["da_porta"] == "1" for p in puxadores)


def test_mesa_redonda_e_puff_em_l() -> None:
    """Forma vira sólido extrudado; a mesa ganha tampo na forma e pés por dentro dela."""
    from interiores_core.carregar import ProjetoCarregado
    from interiores_core.modelo import DadosComodo

    c = carregar(DADOS)
    med = {"origem": "projeto"}

    def m(id_: str, tipo: str, **extra: object) -> dict[str, object]:
        return {"id": id_, "tipo": tipo, "centro": [1500, 1500], "rotacao": 0,
                "largura": {"valor": 1000, **med}, "profundidade": {"valor": 1000, **med},
                "altura": {"valor": 750, **med}, **extra}  # fmt: skip

    dados = c.dados_comodos["quarto"].model_dump(mode="json", exclude_none=True)
    dados["moveis"] = [m("mesa", "mesa", forma="redondo"), m("puff", "banco", forma="L")]
    novo = ProjetoCarregado(
        pasta=c.pasta, projeto=c.projeto,
        dados_comodos={**c.dados_comodos, "quarto": DadosComodo.model_validate(dados)},
        variacoes={},
    )  # fmt: skip
    cena = montar_cena(novo, "quarto")
    prismas = {p["nome"]: p for p in cena["prismas"]}
    tampo = prismas["mesa-tampo"]
    assert len(tampo["contorno"]) > 30 and tampo["extras"] == {"movel": "mesa", "parte": "tampo"}
    assert (tampo["z0"], tampo["z1"]) == (720, 750)
    pes = [cx for cx in cena["caixas"] if cx["nome"].startswith("mesa-pe")]
    assert len(pes) == 4
    assert all(Polygon(tampo["contorno"]).contains(Point(cx["centro"][:2])) for cx in pes)
    puff = prismas["puff-corpo"]
    assert len(puff["contorno"]) == 6 and (puff["z0"], puff["z1"]) == (0, 750)


def test_tipos_de_porta_e_janela_no_3d(copia: Path) -> None:
    arq = copia / "projeto.json"
    dados = json.loads(arq.read_text(encoding="utf-8"))
    for a in dados["pavimentos"][0]["aberturas"]:
        if a["id"] == "porta-quarto":
            a.update(folha="camarao", estilo="vidro")
        elif a["id"] == "janela-quarto":
            a.update(abertura="basculante", folhas=1)
    arq.write_text(json.dumps(dados), encoding="utf-8")
    cena = montar_cena(carregar(copia), "quarto")
    nomes = _nomes(cena["caixas"])
    # camarão: duas folhas de meia largura, cada uma com o visor de vidro
    assert {"porta-porta-quarto-0", "porta-porta-quarto-1"} <= nomes
    assert {"porta-porta-quarto-0-vidro", "porta-porta-quarto-1-vidro"} <= nomes
    folha = next(c for c in cena["caixas"] if c["nome"] == "porta-porta-quarto-0")
    assert folha["tamanho"][0] < 400  # meia folha (porta de 800)
    # basculante: palhetas horizontais e puxador, sem montante
    assert {
        "caixilho-janela-quarto-p1",
        "caixilho-janela-quarto-p2",
        "caixilho-janela-quarto-px",
    } <= nomes
    assert not any(n.startswith("caixilho-janela-quarto-m") for n in nomes)


def test_acabamento_puxador_e_pes(copia: Path) -> None:
    arq = copia / "comodos" / "quarto.json"
    original = json.loads(arq.read_text(encoding="utf-8"))

    def cena_com(gr: dict[str, str], cama: dict[str, str]) -> dict[str, Any]:
        dados = json.loads(json.dumps(original))
        for m in dados["moveis"]:
            m.update(gr if m["id"] == "guarda-roupa" else cama if m["id"] == "cama" else {})
        arq.write_text(json.dumps(dados), encoding="utf-8")
        return montar_cena(carregar(copia), "quarto")

    def puxadores(cena: dict[str, Any]) -> list[dict[str, Any]]:
        return [c for c in cena["caixas"] if c["nome"].startswith("guarda-roupa-puxador")]

    cena = cena_com(
        {"acabamento": "madeira_escura", "puxador": "perfil"}, {"acabamento": "laca_brilho"}
    )
    mats = cena["materiais"]
    assert mats["movel-guarda-roupa"]["textura"] == "madeira"
    assert mats["movel-cama"]["rugosidade"] == 0.12 and "textura" not in mats["movel-cama"]
    assert all(p["material"] == "metal" for p in puxadores(cena))
    cava = puxadores(cena_com({"puxador": "cava"}, {}))
    assert cava and all(p["material"] == "sombra" and p["tamanho"][1] <= 2 for p in cava)


@pytest.mark.parametrize("item", catalogo._ITENS, ids=lambda i: i.tipo)
def test_todo_movel_do_catalogo_tem_as_partes_que_declara(item: Any) -> None:
    """Cada parte com cor própria (aba Cores) tem pelo menos uma peça no 3D, em todo modelo."""
    from interiores_render.cena import _Feitio

    class _CenaFalsa:
        materiais = {"mat": {"cor": "#ffffff"}}  # noqa: RUF012

        def material(self, nome: str, cor: str, **extra: Any) -> str:
            return nome

    for mod in item.modelos:
        m = Movel.model_validate(catalogo.novo_movel(item.tipo, "x", (0, 0), mod.id))
        f = _Feitio(_CenaFalsa(), m, "mat")  # type: ignore[arg-type]
        construtor = {"portas": "portas", "prateleiras": "prateleiras"}.get(
            item.simbolo.value, item.simbolo.value
        )
        if sala_planejada.eh_sofa_cama(m):
            construtor = "sofa_cama"
        elif m.construcao is not None:
            construtor = "planejado"
        getattr(f, construtor, lambda: None)()
        if item.simbolo.value == "generico":
            continue
        achadas = {parte_da_peca(p.nome) for p in f.pecas}
        faltam = set(partes_do_movel(m)) - achadas
        assert not faltam, f"{item.tipo}/{mod.id}: sem peça para {faltam}"


@pytest.mark.parametrize("lado", ["esquerda", "direita"])
@pytest.mark.parametrize("pes", [None, "rodape"])
def test_sofa_em_l_peca_a_peca(lado: str, pes: str | None) -> None:
    """Sofá de canto: montado com encosto, braços, almofadas e pés, tudo dentro do L."""
    from interiores_render.cena import _Feitio

    class _CenaFalsa:
        materiais = {"mat": {"cor": "#ffffff"}}  # noqa: RUF012

        def material(self, nome: str, cor: str, **extra: Any) -> str:
            return nome

    dados = catalogo.novo_movel("sofa", "s", (0, 0), "canto")
    dados["lado_l"] = lado
    if pes:
        dados["pes"] = pes
    m = Movel.model_validate(dados)
    f = _Feitio(_CenaFalsa(), m, "mat")  # type: ignore[arg-type]
    f.assento_l()
    contorno = geometria.contorno_local(m).buffer(1)
    for p in f.pecas:
        x0, y0, _, x1, y1, _ = p.caixa
        assert x0 < x1 and y0 < y1, p.nome
        assert contorno.contains(Polygon([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])), p.nome
    partes = {parte_da_peca(p.nome) for p in f.pecas}
    assert set(partes_do_movel(m)) <= partes
    # almofadas de assento nos dois trechos: a do braço do L fica do lado escolhido
    almofadas = [p.caixa for p in f.pecas if p.nome.startswith("almofada")]
    na_frente = [c for c in almofadas if c[1] > 0]
    assert na_frente and all((c[0] > 0) == (lado == "esquerda") for c in na_frente)


def test_sofa_em_l_na_cena() -> None:
    """Na cena o sofá em L sai em peças (caixas), não como bloco extrudado."""
    from interiores_core.carregar import ProjetoCarregado
    from interiores_core.modelo import DadosComodo

    c = carregar(DADOS)
    dados = c.dados_comodos["quarto"].model_dump(mode="json", exclude_none=True)
    dados["moveis"] = [catalogo.novo_movel("sofa", "sofa", (1600, 1500), "canto")]
    novo = ProjetoCarregado(
        pasta=c.pasta, projeto=c.projeto,
        dados_comodos={**c.dados_comodos, "quarto": DadosComodo.model_validate(dados)},
        variacoes={},
    )  # fmt: skip
    cena = montar_cena(novo, "quarto")
    assert not [p for p in cena["prismas"] if p["nome"].startswith("sofa-")]
    nomes = {cx["nome"] for cx in cena["caixas"] if cx["nome"].startswith("sofa-")}
    assert {"sofa-encosto", "sofa-encosto-l", "sofa-braco-e", "sofa-braco-d"} <= nomes


@pytest.mark.parametrize("modelo", ["reta_gaveteiro", "l_gaveteiro", "cozinha_l"])
def test_bancada_no_3d(modelo: str) -> None:
    """Tampo, pernas e módulos dentro do contorno da bancada; módulos sob o tampo."""
    from interiores_render.cena import _Feitio

    class _CenaFalsa:
        materiais = {"mat": {"cor": "#ffffff"}}  # noqa: RUF012

        def material(self, nome: str, cor: str, **extra: Any) -> str:
            return nome

    m = Movel.model_validate(catalogo.novo_movel("bancada", "b", (0, 0), modelo))
    f = _Feitio(_CenaFalsa(), m, "mat")  # type: ignore[arg-type]
    f.bancada()
    contorno = geometria.contorno_local(m).buffer(1)
    nomes = [p.nome for p in f.pecas]
    assert len(nomes) == len(set(nomes)), "nomes repetidos viram o mesmo objeto no Blender"
    e = 25 if m.altura.valor < 800 else 30
    for p in f.pecas:
        x0, y0, _, x1, y1, z1 = p.caixa
        if not p.nome.startswith("puxador"):  # a barra sai 25 mm da frente (passa do beiral)
            assert contorno.contains(Polygon([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])), p.nome
        if not p.nome.startswith("tampo"):
            assert z1 <= m.altura.valor - e + 1, p.nome  # tudo embaixo do tampo
    assert set(partes_do_movel(m)) <= {parte_da_peca(n) for n in nomes}


def test_pilar_viga_e_laje(copia: Path) -> None:
    """Pilar recorta a parede (sem faces sobrepostas), viga só fora das paredes, laje no
    lugar do teto e escondida nas vistas de cima; no pavimento, uma vez só."""
    arq = copia / "projeto.json"
    d = json.loads(arq.read_text(encoding="utf-8"))
    med = {"origem": "estimada"}
    d["pavimentos"][0]["estrutura"] = [
        {"id": "pl", "tipo": "pilar", "centro": [0, 0],
         "largura": {"valor": 300, **med}, "profundidade": {"valor": 300, **med}},
        {"id": "vg", "tipo": "viga", "inicio": [0, 2000], "fim": [3200, 2000],
         "largura": {"valor": 150, **med}, "altura": {"valor": 400, **med}},
        {"id": "lj", "tipo": "laje", "espessura": {"valor": 120, **med}},
    ]  # fmt: skip
    arq.write_text(json.dumps(d), encoding="utf-8")
    c = carregar(copia)
    cena = montar_cena(c, "quarto")
    prismas = cena["prismas"]
    nomes = _nomes(prismas)
    assert "teto" not in nomes  # a laje faz o teto
    laje = [p for p in prismas if p.get("extras", {}).get("estrutura") == "lj"]
    assert laje and all(p["z0"] == 2600 and p["z1"] == 2720 for p in laje)
    assert all(p["oculto_em"] == ["superior"] for p in laje)
    pilar = next(p for p in prismas if p["nome"] == "pilar-pl")
    assert (pilar["z0"], pilar["z1"]) == (0, 2600)
    paredes = unary_union(
        [Polygon(p["contorno"]) for p in prismas if p["nome"].startswith("parede-")]
    )
    assert paredes.intersection(Polygon(pilar["contorno"])).area < 1  # a parede desvia do pilar
    vigas = [p for p in prismas if p["nome"].startswith("viga-vg")]
    assert vigas and all((p["z0"], p["z1"]) == (2200, 2600) for p in vigas)

    pav = montar_cena_pavimento(c, "terreo")
    assert sum(p["nome"] == "pilar-pl" for p in pav["prismas"]) == 1
    lajes = [p for p in pav["prismas"] if p.get("extras", {}).get("estrutura") == "lj"]
    assert len(lajes) == 1 and lajes[0]["oculto_em"] == ["superior", "perspectiva"]
    assert not any(p["nome"].startswith("teto") for p in pav["prismas"])


def test_escada_e_furo_na_laje(copia: Path) -> None:
    """Degraus maciços do piso ao topo de cada um; a laje sai em pedaços sem buraco, sem
    cobrir o vão da escada."""
    arq = copia / "projeto.json"
    d = json.loads(arq.read_text(encoding="utf-8"))
    med = {"origem": "projeto"}
    d["pavimentos"][0]["estrutura"] = [
        {"id": "lj", "tipo": "laje", "espessura": {"valor": 120, **med}},
        {"id": "esc", "tipo": "escada", "forma": "U", "inicio": [400, 600],
         "largura": {"valor": 900, **med}},
    ]  # fmt: skip
    arq.write_text(json.dumps(d), encoding="utf-8")
    cena = montar_cena(carregar(copia), "quarto")
    degraus = [p for p in cena["prismas"] if p["nome"].startswith("degrau-esc-")]
    assert len(degraus) == 15 and all(p["z0"] == 0 for p in degraus)
    assert sorted(p["z1"] for p in degraus)[-1] == pytest.approx(15 * 2720 / 16)
    laje = [Polygon(p["contorno"]) for p in cena["prismas"] if p["nome"].startswith("laje-lj")]
    assert len(laje) > 1 and all(not p.interiors for p in laje)  # cortada em volta do furo
    ultimo = max(degraus, key=lambda p: p["z1"])
    assert unary_union(laje).intersection(Polygon(ultimo["contorno"])).area < 1


def _dois_andares(copia: Path) -> Path:
    """O térreo com laje e escada em U, e um andar de cima igual (ids com "-2") na cota
    2720 (pé-direito 2600 + laje 120)."""
    arq = copia / "projeto.json"
    d = json.loads(arq.read_text(encoding="utf-8"))
    med = {"origem": "projeto"}
    terreo = d["pavimentos"][0]
    terreo["estrutura"] = [
        {"id": "lj", "tipo": "laje", "espessura": {"valor": 120, **med}},
        {"id": "esc", "tipo": "escada", "forma": "U", "inicio": [400, 600],
         "largura": {"valor": 900, **med}},
    ]  # fmt: skip
    sup = json.loads(json.dumps(terreo))
    sup.update(id="superior", cota_piso={"valor": 2720, **med}, estrutura=[])
    novo = lambda x: x if x in (None, "externo") else f"{x}-2"  # noqa: E731
    for c in sup["comodos"]:
        c["id"] = novo(c["id"])
    for w in sup["paredes"]:
        w["lado_a"], w["lado_b"] = novo(w["lado_a"]), novo(w["lado_b"])
    for a in sup["aberturas"]:
        for k in ("de", "para", "abre_para"):
            if k in a:
                a[k] = novo(a[k])
    for i in sup["instalacoes"]:
        if "comodo" in i:
            i["comodo"] = novo(i["comodo"])
    d["pavimentos"].append(sup)
    arq.write_text(json.dumps(d), encoding="utf-8")
    return copia


def test_casa_com_andares_empilhados(copia: Path) -> None:
    """Cada andar na cota do piso dele, marcado com o pavimento; o piso de cima tem o vão
    da escada de baixo."""
    cena = montar_cena_casa(carregar(_dois_andares(copia)))
    assert cena["andares"] == ["terreo", "superior"]
    de = lambda p: p["extras"]["pavimento"]  # noqa: E731
    assert all("pavimento" in p["extras"] for p in cena["prismas"] + cena["caixas"])
    pisos_sup = [p for p in cena["prismas"] if p["nome"].startswith("piso") and de(p) == "superior"]
    assert pisos_sup and all(p["z0"] == 2700 and p["z1"] == 2720 for p in pisos_sup)
    degraus = [Polygon(p["contorno"]) for p in cena["prismas"] if p["nome"].startswith("degrau-")]
    chao = unary_union([Polygon(p["contorno"]) for p in pisos_sup])
    assert chao.intersection(unary_union(degraus[-3:])).area < 1  # o vão está aberto
    paredes_sup = [
        p for p in cena["prismas"] if p["nome"].startswith("parede-") and de(p) == "superior"
    ]
    assert paredes_sup and min(p["z0"] for p in paredes_sup) == 2720
    # a laje do térreo para embaixo do piso de cima (sem faces no mesmo plano)
    laje = [p for p in cena["prismas"] if p["nome"].startswith("laje-")]
    assert laje and all(p["z1"] == 2700 for p in laje)


def test_pivotante_guarnicao_e_veneziana(copia: Path) -> None:
    """Pivotante: a folha atravessa a parede (dos dois lados); guarnição nas duas faces;
    veneziana: palhetas por fora do vidro, na metade do vão (de correr)."""
    arq = copia / "projeto.json"
    d = json.loads(arq.read_text(encoding="utf-8"))
    med = {"origem": "projeto"}
    for a in d["pavimentos"][0]["aberturas"]:
        if a["id"] == "porta-quarto":
            a.update(folha="pivotante", pivo={"valor": 200, **med}, guarnicao={"valor": 50, **med})
        if a["id"] == "janela-quarto":
            a.update(abertura="correr", folhas=2, veneziana=True)
    arq.write_text(json.dumps(d), encoding="utf-8")
    c = carregar(copia)
    cena = montar_cena(c, "quarto")
    caixas = {cx["nome"]: cx for cx in cena["caixas"]}
    folha = caixas["porta-porta-quarto"]
    pav = c.projeto.pavimentos[0]
    porta = next(a for a in pav.aberturas if a.id == "porta-quarto")
    parede = pav.parede(porta.parede)
    assert parede is not None
    # as pontas da folha (centro ± meia largura na direção dela) ficam dos dois lados do eixo
    _, nrm = geometria.direcao(parede)
    r = math.radians(folha["rotacao"])
    meia = folha["tamanho"][0] / 2
    lado = [
        (folha["centro"][0] + k * meia * math.cos(r) - parede.inicio[0]) * nrm[0]
        + (folha["centro"][1] + k * meia * math.sin(r) - parede.inicio[1]) * nrm[1]
        for k in (1, -1)
    ]
    assert lado[0] * lado[1] < 0
    guarnicoes = [n for n in caixas if n.startswith("guarnicao-porta-quarto")]
    assert len(guarnicoes) == 6  # 2 laterais + topo, nas duas faces
    palhetas = [n for n in caixas if n.startswith("veneziana-janela-quarto-p")]
    assert len(palhetas) > 10
    vidro = caixas["vidro-janela-quarto-0"]  # um vidro em cada folha
    janela = next(a for a in pav.aberturas if a.id == "janela-quarto")
    pj = pav.parede(janela.parede)
    assert pj is not None and vidro
    # palhetas do lado de fora (o outro lado do cômodo em relação ao eixo)
    dentro = geometria.poligono_util(pav, pav.comodo("quarto"))  # type: ignore[arg-type]
    p0 = caixas[palhetas[0]]["centro"]
    assert dentro is not None and not dentro.contains(Point(p0[0], p0[1]))


def test_guarda_corpo_na_escada_e_no_vao(copia: Path) -> None:
    """Escada: vidro nascendo no topo de cada degrau e corrimão inclinado a 1,10 m da linha
    dos bocéis; no andar de cima, em volta do vão, do piso a 1,10 m."""
    c = carregar(_dois_andares(copia))
    terreo = montar_cena_pavimento(c, "terreo")
    malhas = {m["nome"]: m for m in terreo["malhas"]}
    vidros = [
        m for n, m in malhas.items() if n.startswith("guarda-corpo-esc-") and n.endswith("-vidro")
    ]
    barras = [
        m
        for n, m in malhas.items()
        if n.startswith("guarda-corpo-esc-") and n.endswith("-corrimao")
    ]
    assert vidros and len(vidros) == len(barras)
    degraus = {round(p["z1"]) for p in terreo["prismas"] if p["nome"].startswith("degrau-esc-")}
    # a base do vidro (vértices de baixo, de 4 em 4: os 2 primeiros) é o topo de um degrau
    bases = {round(v[2]) for m in vidros for k, v in enumerate(m["vertices"]) if k % 4 < 2}
    assert bases <= degraus
    for b in barras:  # corrimão: 5 cm de altura e sobe ao longo do lance (inclinado)
        vs = b["vertices"]
        assert all(
            vs[k + 2][2] - vs[k][2] == pytest.approx(50, abs=0.2) for k in range(0, len(vs), 4)
        )
        assert max(v[2] for v in vs) - min(v[2] for v in vs) > 1000
    assert all(m["material"] == "vidro" for m in vidros)
    cima = montar_cena_pavimento(c, "superior")["malhas"]
    vao = [m for m in cima if m["nome"].startswith("guarda-corpo-vao-esc-")]
    zs = {round(v[2]) for m in vao for v in m["vertices"]}
    assert vao and zs == {0, 1050, 1100}
    casa = montar_cena_casa(c)
    assert any(m["extras"]["pavimento"] == "superior" and m["vertices"][0][2] >= 2720
               for m in casa["malhas"] if m["nome"].startswith("guarda-corpo-vao"))  # fmt: skip


def test_lamina_fechada_e_virada_para_fora() -> None:
    from interiores_render.cena import _lamina

    # sobe em degrau no meio (dois pontos no mesmo lugar) e dobra 90°
    pts = [(0, 0, 0, 1000), (500, 0, 0, 1100), (500, 0, 200, 1100), (500, 500, 200, 1200)]
    verts, faces = _lamina(pts, 40)
    arestas: dict[tuple[int, int], int] = {}
    for f in faces:
        for a, b in zip(f, f[1:] + f[:1], strict=True):
            arestas[(a, b)] = arestas.get((a, b), 0) + 1
    # fechada e coerente: cada aresta aparece uma vez em cada sentido
    assert all(arestas.get((b, a)) == n for (a, b), n in arestas.items())
    # volume pelo teorema da divergência: positivo = faces viradas para fora
    vol = 0.0
    for f in faces:
        p0 = verts[f[0]]
        for k in range(1, len(f) - 1):
            p1, p2 = verts[f[k]], verts[f[k + 1]]
            cruz = (
                p1[1] * p2[2] - p1[2] * p2[1],
                p1[2] * p2[0] - p1[0] * p2[2],
                p1[0] * p2[1] - p1[1] * p2[0],
            )
            vol += sum(a * b for a, b in zip(p0, cruz, strict=True)) / 6
    assert vol > 0
    assert _lamina([(0, 0, 0, 1)], 40) == ([], [])


def test_decoracao_so_quando_pedida_e_sem_invadir_moveis() -> None:
    """Decoração só na foto: some com ``decorar=False``; o tapete fica dentro do cômodo e
    nada da decoração ocupa o lugar de um móvel alto."""
    carregado = carregar(DADOS)
    sem = montar_cena(carregado, "quarto", None, 160, 100, 1, ("perspectiva",))
    assert not [c for c in sem["caixas"] if c["nome"].startswith("deco-")]
    com = montar_cena(carregado, "quarto", None, 160, 100, 1, ("perspectiva",), decorar=True)
    deco = {c["nome"]: c for c in com["caixas"] if c["nome"].startswith("deco-")}
    assert "deco-tapete" in deco and any(n.startswith("deco-quadro") for n in deco)
    assert any(m["nome"].startswith("deco-planta-folha") for m in com["malhas"])
    assert "cama-manta" in {c["nome"] for c in com["caixas"]}
    pav = carregado.projeto.pavimentos[0]
    quarto = pav.comodo("quarto")
    assert quarto is not None
    util = geometria.poligono_util(pav, quarto)
    assert util is not None
    altos = unary_union(
        [
            geometria.poligono_movel(m)
            for m in carregado.dados_comodos["quarto"].moveis
            if m.ocupa_piso and m.altura.valor >= 700 and m.tipo != "cama"
        ]
    )
    tapete = deco["deco-tapete"]
    (cx, cy, _), (lx, ly, _) = tapete["centro"], tapete["tamanho"]
    pegada = rotate(box(cx - lx / 2, cy - ly / 2, cx + lx / 2, cy + ly / 2), tapete["rotacao"])
    assert util.contains(pegada) and not pegada.intersects(altos)
    for nome, c in deco.items():
        if "quadro" in nome or "varao" in nome:
            continue  # na parede, acima dos móveis
        assert not Point(c["centro"][:2]).within(altos), nome
    # a câmera não fica dentro da planta
    x, y, _ = com["cameras"][0]["posicao"]
    vaso = deco["deco-planta-vaso"]["centro"]
    assert math.dist((x, y), vaso[:2]) > 300


def test_arredores_pela_porta_e_pela_janela() -> None:
    """Na foto: o vizinho pela porta (cores padrão, materiais próprios) e o lado de fora;
    tudo some na vista de cima. A cena da tela (sem vistas) fica só com o cômodo."""
    carregado = carregar(DADOS)
    tela = montar_cena(carregado, "quarto", None, 160, 100, 1, ())
    assert not [p for p in tela["prismas"] if p["nome"].startswith("fora-")]
    foto = montar_cena(carregado, "quarto", None, 160, 100, 1, ("perspectiva", "superior"))
    pecas = foto["prismas"] + foto["caixas"] + foto["malhas"]
    do_quarto = {p["nome"] for p in tela["prismas"] + tela["caixas"] + tela["malhas"]}
    vizinho = [p for p in pecas if p["nome"].endswith("-banheiro") and p["nome"] not in do_quarto]
    assert vizinho and all("superior" in p["oculto_em"] for p in vizinho)
    assert all(p["material"].endswith("~banheiro") for p in vizinho)
    assert "parede~banheiro" in foto["materiais"]
    fora = {p["nome"] for p in foto["prismas"] if p["nome"].startswith("fora-")}
    assert {"fora-chao", "fora-calcada", "fora-muro0"} <= fora  # casa térrea: com muro
    assert len(foto["luzes"]) == len(tela["luzes"]) + 1  # a luz do teto do banheiro
    # nada do lado de fora engole a câmera
    x, y, _ = foto["cameras"][0]["posicao"]
    for p in foto["prismas"]:
        if p["nome"].startswith("fora-") and p["z1"] > 0:
            assert not Polygon(p["contorno"]).contains(Point(x, y)), p["nome"]


CASA_VARANDA = Path(__file__).resolve().parents[3] / "projetos" / "casa-varanda"


def test_vista_integrada_pelo_vao_largo() -> None:
    """Cozinha aberta para a sala: a câmera fica na sala e vê a frente da torre."""
    c = carregar(CASA_VARANDA)
    vistas = {v["nome"] for v in vistas_do_comodo(c, "cozinha")}
    assert "integrada" in vistas
    cena = montar_cena(c, "cozinha", vistas=("integrada",))
    sala = c.projeto.pavimentos[1].comodo("sala")
    assert sala is not None
    util = geometria.poligono_util(c.projeto.pavimentos[1], sala)
    assert util is not None and util.contains(Point(cena["cameras"][0]["posicao"][:2]))
    nomes = _nomes(cena["prismas"])
    assert "soleira-passagem-cozinha" in nomes  # o piso passa pelo vão
    assert "verga-passagem-cozinha" not in nomes  # vão até o teto


def test_nicho_sem_porta_e_oco() -> None:
    """Sem porta nem gaveta o móvel não é uma caixa cheia: o fundo fica atrás."""
    cena = montar_cena(carregar(CASA_VARANDA), "cozinha", vistas=())
    pecas = {p["nome"]: p for p in cena["caixas"] if p["nome"].startswith("nicho-janela-")}
    assert "nicho-janela-caixa" not in pecas and "nicho-janela-chapa0" in pecas
    assert pecas["nicho-janela-nicho0"]["tamanho"][1] == 8


@pytest.mark.parametrize(
    ("tipo", "modelo", "peca"),
    [
        ("secadora", "empilhada", "porta0"),
        ("cestos", "roupa", "cesto2"),
        ("cestos", "organizadores", "toalha0"),
        ("varao", "120", "cabide0"),
        ("quadros", "trio", "moldura2"),
    ],
)
def test_pecas_da_lavanderia_dentro_do_movel(tipo: str, modelo: str, peca: str) -> None:
    from interiores_render.cena import _Feitio

    class _CenaFalsa:
        def material(self, nome: str, cor: str, **_: object) -> str:
            return nome

    m = Movel.model_validate(catalogo.novo_movel(tipo, "x", (0, 0), modelo))
    f = _Feitio(_CenaFalsa(), m, "mat")  # type: ignore[arg-type]
    {"secadora": f.maquina, "cestos": f.cestos, "varao": f.varao, "quadros": f.quadros}[tipo]()
    assert peca in {x.nome for x in f.pecas}
    w, d = m.largura.valor / 2, m.profundidade.valor / 2
    for x in f.pecas:
        x0, y0, z0, x1, y1, z1 = x.caixa
        assert x0 < x1 and y0 < y1 and z0 < z1, x.nome
        assert -w <= x0 and x1 <= w and -d <= y0 and y1 <= d + 30, x.nome
        assert f.base - 1 <= z0 and z1 <= f.topo + 2, x.nome


def test_churrasqueira_revestida_e_torre_reta_ate_o_teto() -> None:
    from interiores_render.cena import _Feitio

    class _CenaFalsa:
        def material(self, nome: str, cor: str, **_: object) -> str:
            return nome

    m = Movel.model_validate(catalogo.novo_movel("churrasqueira", "x", (0, 0), "revestida_100"))
    f = _Feitio(_CenaFalsa(), m, "mat")  # type: ignore[arg-type]
    f.churrasqueira()
    torre = [p for p in f.pecas if p.nome.startswith("coifa")]
    assert {(p.caixa[0], p.caixa[3]) for p in torre} == {(-500.0, 500.0)}
    assert max(p.caixa[5] for p in torre) == pytest.approx(f.topo, abs=5)
    assert not any(p.nome.startswith("chamine") for p in f.pecas)


def test_planejado_com_nicho_aberto_e_oco_e_tem_pes() -> None:
    """Vão sem porta ao lado de portas e gavetas: só chapas, com o fundo do nicho atrás."""
    from interiores_render.cena import _Feitio

    class _CenaFalsa:
        def material(self, nome: str, cor: str, **_: object) -> str:
            return nome

    m = Movel.model_validate(catalogo.novo_movel("aparador", "x", (0, 0), "atras_sofa"))
    f = _Feitio(_CenaFalsa(), m, "mat")  # type: ignore[arg-type]
    f.planejado()
    pecas = {p.nome: p.caixa for p in f.pecas}
    assert "caixa" not in pecas and "chapa0" in pecas
    assert pecas["nicho0"][4] == -175 + 8
    assert pecas["pe0"][2] == 0 and pecas["pe0"][5] == 100
    assert min(c[2] for n, c in pecas.items() if not n.startswith("pe")) == 100


def test_forro_rebaixado_some_de_cima_e_nao_divide_plano() -> None:
    """Vista de cima da sala: o forro tampava o balcão, e o topo dele riscava com o da
    travessa da passagem (as duas a 2700 mm)."""
    cena = montar_cena(carregar(CASA_VARANDA), "sala", vistas=())
    pecas = {p["nome"]: p for p in cena["caixas"]}
    forro = pecas["forro-balcao-caixa-forro"]
    assert forro["oculto_em"] == ["superior"] and forro["extras"]["rebaixado"] == "1"
    travessa = pecas["batente-passagem-cozinha-t"]
    topo = travessa["centro"][2] + travessa["tamanho"][2] / 2
    assert topo < forro["centro"][2] + forro["tamanho"][2] / 2


@pytest.mark.parametrize(("banho", "sentido"), [("banho-1", 1), ("banho-2", -1)])
def test_chuveiro_na_parede_lateral_do_box(banho: str, sentido: int) -> None:
    """O ponto de água está na parede do lado do box: o braço sai dela para dentro."""
    c = carregar(CASA_VARANDA)
    cena = montar_cena(c, banho, vistas=())
    box_ = next(m for m in c.dados_comodos[banho].moveis if m.tipo == "box")
    braco = next(p for p in cena["caixas"] if p["nome"] == f"chuveiro-{box_.id}-braco")
    parede = box_.centro[0] - sentido * box_.largura.valor / 2
    assert braco["centro"][:2] == [parede + sentido * 165, box_.centro[1]]
    assert braco["rotacao"] % 180 == 0  # deitado em x
