"""Piso, cerâmica e forro na cena (o que o Blender e o visor desenham)."""

import json
import shutil
from pathlib import Path
from typing import Any

import pytest
from shapely import Polygon
from shapely.ops import unary_union

from interiores_core.carregar import carregar
from interiores_render.cena import montar_cena, montar_cena_casa, montar_cena_pavimento

DADOS = Path(__file__).resolve().parents[2] / "core" / "tests" / "dados" / "casa"
PLACA = {
    "tipo": "porcelanato",
    "comprimento": {"valor": 1200, "origem": "projeto"},
    "largura": {"valor": 600, "origem": "projeto"},
}


def rebaixo(mm: int) -> dict[str, Any]:
    return {"valor": mm, "origem": "projeto"}


@pytest.fixture
def com(tmp_path: Path) -> Any:
    def montar(**campos: Any) -> Any:
        destino = tmp_path / "casa"
        shutil.copytree(DADOS, destino, dirs_exist_ok=True)
        arq = destino / "projeto.json"
        d = json.loads(arq.read_text(encoding="utf-8"))
        c = next(c for c in d["pavimentos"][0]["comodos"] if c["id"] == "quarto")
        c.update(campos)
        arq.write_text(json.dumps(d), encoding="utf-8")
        return carregar(destino)

    return montar


def pecas(cena: dict[str, Any], nome: str) -> list[dict[str, Any]]:
    return [p for p in cena["prismas"] if p["nome"] == nome]


def test_piso_com_tamanho_e_rejunte(com: Any) -> None:
    piso = {**PLACA, "acabamento": "polido", "rejunte": "#112233", "assentamento": "diagonal"}
    m = montar_cena(com(revestimento_piso=piso), "quarto", vistas=())["materiais"]["piso"]
    assert m["textura"] == "placa" and m["rugosidade"] == 0.06
    assert (m["placa"]["comprimento"], m["placa"]["largura"]) == (1200, 600)
    assert (m["placa"]["cor_junta"], m["placa"]["angulo"]) == ("#112233", 45)


def test_ceramica_nao_tapa_porta_nem_janela_e_tira_o_rodape(com: Any) -> None:
    cena = montar_cena(com(revestimentos=[PLACA]), "quarto", vistas=())
    placas = [p for p in cena["prismas"] if p["nome"].startswith("revestimento-")]
    assert placas and all(p["extras"]["revestimento"] == "1" for p in placas)
    assert all(p["z1"] > p["z0"] for p in placas)
    assert not [p for p in cena["prismas"] if p["nome"].startswith("rodape-")]
    piso = unary_union([Polygon(p["contorno"]) for p in pecas(cena, "piso")])
    assert all(piso.buffer(1).contains(Polygon(p["contorno"])) for p in placas)  # por dentro
    assert any(p["z0"] == 0 and p["z1"] > 2000 for p in placas)
    assert any(p["z0"] >= 2000 for p in placas)  # em cima da porta


@pytest.mark.parametrize("tipo", ["madeira", "pvc", "gesso", "ripado"])
def test_forro_desce_do_teto_e_leva_a_luz_junto(com: Any, tipo: str) -> None:
    sem = montar_cena(com(forro=None), "quarto", vistas=())
    cena = montar_cena(com(forro={"tipo": tipo, "rebaixo": rebaixo(200)}), "quarto", vistas=())
    forro = pecas(cena, "forro")
    teto = min(p["z0"] for p in pecas(sem, "teto"))
    assert min(p["z0"] for p in forro) == teto - 200
    assert all("superior" in p["oculto_em"] for p in forro)
    assert (len(forro) > 10) == (tipo == "ripado")

    def luz(c: dict[str, Any]) -> list[float]:
        return [x["centro"][2] for x in c["caixas"] if x["nome"].startswith("luminaria-")]

    assert luz(cena) == [z - 200 for z in luz(sem)]


def test_sanca_tem_meio_aberto_e_fita_de_led(com: Any) -> None:
    f = {"tipo": "gesso", "borda": "sanca", "rebaixo": rebaixo(150)}
    cena = montar_cena(com(forro=f), "quarto", vistas=())
    area = sum(Polygon(p["contorno"]).area for p in pecas(cena, "forro"))
    assert 0 < area < 0.9 * Polygon(pecas(cena, "piso")[0]["contorno"]).area
    assert pecas(cena, "forro-led")
    assert cena["materiais"]["led_sanca"]["emissao"]


def test_pavimento_e_casa_levam_os_acabamentos(com: Any) -> None:
    c = com(
        revestimento_piso=PLACA,
        revestimentos=[PLACA],
        forro={"tipo": "pvc", "rebaixo": rebaixo(100)},
    )
    for cena in (montar_cena_pavimento(c, "terreo"), montar_cena_casa(c)):
        assert pecas(cena, "forro-quarto")
        assert cena["materiais"]["piso-quarto"]["placa"]["comprimento"] == 1200
        assert all(p["material"] in cena["materiais"] for p in cena["prismas"])
