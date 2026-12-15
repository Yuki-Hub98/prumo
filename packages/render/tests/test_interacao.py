"""O que se mexe no 3D: toda peça com ação aponta para um movimento que existe, as portas
fecham no vão e nada abre para dentro do próprio móvel."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import pytest

from interiores_core import catalogo, geometria
from interiores_core.carregar import carregar
from interiores_core.modelo import Movel, Porta
from interiores_render.cena import _Feitio, montar_cena, montar_cena_casa, montar_cena_pavimento
from interiores_render.interacao import Movimento

CASA = Path(__file__).resolve().parents[2] / "core" / "tests" / "dados" / "casa"
CASA_VARANDA = Path(__file__).resolve().parents[3] / "projetos" / "casa-varanda"


class _CenaFalsa:
    def __init__(self) -> None:
        self.materiais: dict[str, dict[str, Any]] = {"mat": {"cor": "#ffffff"}}

    def material(self, nome: str, cor: str, **_: object) -> str:
        self.materiais[nome] = {"cor": cor}
        return nome


def _mover(p: tuple[float, float, float], m: Movimento) -> tuple[float, float, float]:
    """Rodrigues: ``p`` girado em volta do eixo do movimento e deslocado."""
    a = math.radians(m.angulo)
    c, s = math.cos(a), math.sin(a)
    v = [p[i] - m.pivo[i] for i in range(3)]
    k = m.eixo
    kv = sum(k[i] * v[i] for i in range(3))
    x = (k[1] * v[2] - k[2] * v[1], k[2] * v[0] - k[0] * v[2], k[0] * v[1] - k[1] * v[0])
    r = [v[i] * c + x[i] * s + k[i] * kv * (1 - c) + m.pivo[i] + m.vetor[i] for i in range(3)]
    return (r[0], r[1], r[2])


def _feitio(tipo: str, modelo: str | None = None) -> _Feitio:
    m = Movel.model_validate(catalogo.novo_movel(tipo, "x", (0, 0), modelo))
    cena: Any = _CenaFalsa()
    from interiores_render.cena import _Cena

    f = _Feitio(cena, m, "mat")
    f.pecas, f.acoes = _Cena.montar_movel(cena, m, "mat")
    return f


@pytest.mark.parametrize("cena", [
    montar_cena(carregar(CASA), "quarto", vistas=()),
    montar_cena_pavimento(carregar(CASA_VARANDA), "superior", vistas=()),
    montar_cena_casa(carregar(CASA_VARANDA)),
])  # fmt: skip
def test_toda_peca_aponta_para_um_movimento_que_existe(cena: dict[str, Any]) -> None:
    acoes = {a["id"]: a for a in cena["acoes"]}
    assert acoes and len(acoes) == len(cena["acoes"])  # ids únicos
    usadas = set()
    for p in [*cena["prismas"], *cena["caixas"], *cena["malhas"]]:
        acao = p.get("extras", {}).get("acao")
        if acao is None:
            continue
        usadas.add(acao)
        a = acoes[acao]
        if a["tipo"] in ("abrir", "girar"):
            assert int(p["extras"]["mov"]) < len(a["movimentos"]), p["nome"]
    assert usadas == set(acoes)  # nenhuma ação sem peça para clicar


TIPOS = [
    ("geladeira", None), ("comoda", None), ("criado_mudo", None),
    ("forno", None), ("pia", None), ("armario", None), ("maquina_lavar", None),
    ("balcao", "armarios_170"), ("aparador", "atras_sofa"), ("rack", "tv_portas"),
]  # fmt: skip


@pytest.mark.parametrize(("tipo", "modelo"), TIPOS)
def test_portas_e_gavetas_abrem_para_fora(tipo: str, modelo: str | None) -> None:
    """Aberta, a ponta mais longe da dobradiça (ou a frente da gaveta) sai do móvel."""
    f = _feitio(tipo, modelo)
    acoes = {a.id: a for a in f.acoes if a.tipo == "abrir"}
    assert acoes
    for id_, a in acoes.items():
        frente = -1.0 if tipo == "balcao" else 1.0
        folgas = []
        for p in f.pecas:
            if p.extras.get("acao") != id_:
                continue
            x0, y0, z0, x1, y1, z1 = p.caixa
            mov = a.movimentos[int(p.extras["mov"])]
            for x in (x0, x1):
                for z in (z0, z1):
                    y = y1 if frente > 0 else y0
                    folgas.append((_mover((x, y, z), mov)[1] - y) * frente)
        assert max(folgas) > 100, id_
        assert min(folgas) > -60, id_  # no máximo a espessura da folha junto da dobradiça


def test_porta_do_comodo_fecha_no_vao() -> None:
    c = carregar(CASA_VARANDA)
    cena = montar_cena_pavimento(c, "superior", vistas=())
    pav = next(p for p in c.projeto.pavimentos if p.id == "superior")
    folhas = {p["extras"].get("acao"): p for p in cena["caixas"] if p["nome"].startswith("porta-")}
    conferidas = 0
    for a in cena["acoes"]:
        porta = next((x for x in pav.aberturas if a["id"] == f"abertura/{x.id}"), None)
        if not isinstance(porta, Porta) or porta.folha != "giro":
            continue
        assert a["aberta"]
        parede = pav.parede(porta.parede)
        assert parede is not None
        m = a["movimentos"][0]
        mov = Movimento(tuple(m["pivo"]), tuple(m["eixo"]), m["angulo"], tuple(m["vetor"]))
        x, y, _ = _mover(tuple(folhas[a["id"]]["centro"]), mov)
        u, n = geometria.direcao(parede)
        dx, dy = x - parede.inicio[0], y - parede.inicio[1]
        meio = porta.distancia_inicio.valor + porta.largura.valor / 2
        assert dx * u[0] + dy * u[1] == pytest.approx(meio, abs=2)
        assert abs(dx * n[0] + dy * n[1]) == pytest.approx(parede.espessura.valor / 2, abs=2)
        conferidas += 1
    assert conferidas >= 4


def test_sofa_cama_estica_e_o_assento_continua_inteiro() -> None:
    """Esticado, o que sobra atrás encosta no que foi para a frente (sem buraco)."""
    for modelo in ("sofa_cama_3", "sofa_cama_3_aberto"):
        f = _feitio("sofa", modelo)
        (a,) = [x for x in f.acoes if x.id == "sofa"]
        assert a.aberta
        andam = [p for p in f.pecas if p.extras.get("acao") == "sofa" and "almofada" in p.nome]
        ficam = [p for p in f.pecas if "acao" not in p.extras and p.nome.startswith("almofada")]
        assert min(p.caixa[1] for p in andam) <= max(p.caixa[4] for p in ficam) + 5


def test_agua_luz_e_tela() -> None:
    cena = montar_cena_pavimento(carregar(CASA_VARANDA), "superior", vistas=())
    tipos = {a["tipo"] for a in cena["acoes"]}
    assert {"abrir", "luz", "agua", "tela", "fogo"} <= tipos
    for a in cena["acoes"]:
        if a["tipo"] == "agua":
            assert a["pontos"] and a["pontos"][0][2] > a["ate"] and a["raio"] > 0
        if a["tipo"] in ("luz", "fogo"):
            assert a["pontos"] and a["cor"]
