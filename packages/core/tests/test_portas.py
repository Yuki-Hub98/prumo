"""Largura mínima de porta: geral, de banheiro e de entrada; limites do regras.toml."""

from collections.abc import Callable
from typing import Any

from apoio import item, pav

from interiores_core.modelo import Projeto
from interiores_core.regras import checar


def _estreitas(p: Projeto, regras: Any = None) -> dict[str, str]:
    return {
        x.elemento or "": x.mensagem
        for x in checar(p, regras=regras)
        if x.codigo == "porta_estreita"
    }


def _largura(d: dict[str, Any], porta: str, mm: int) -> None:
    item(pav(d)["aberturas"], porta)["largura"] = {"valor": mm, "origem": "trena"}


def test_portas_da_casa_passam(montar: Callable[[], Projeto]) -> None:
    # entrada do quarto 80 cm (mínimo 80) e banheiro 70 cm (mínimo 60)
    assert _estreitas(montar()) == {}


def test_minimo_por_tipo_de_porta(casa_dict: dict[str, Any], montar: Callable[[], Projeto]) -> None:
    _largura(casa_dict, "porta-quarto", 750)  # dá para fora: entrada, mínimo 80
    _largura(casa_dict, "porta-banheiro", 550)  # banheiro: mínimo 60
    e = _estreitas(montar())
    assert set(e) == {"porta-quarto", "porta-banheiro"}
    assert (
        "porta de entrada 'porta-quarto' com 75 cm" in e["porta-quarto"]
        and "80 cm" in e["porta-quarto"]
    )
    assert "porta de banheiro" in e["porta-banheiro"] and "mínimo é 60 cm" in e["porta-banheiro"]
    # 65 cm entre dois cômodos secos: o mínimo geral é 70
    item(pav(casa_dict)["comodos"], "banheiro")["tipo"] = "escritorio"
    _largura(casa_dict, "porta-banheiro", 650)
    assert "mínimo é 70 cm" in _estreitas(montar())["porta-banheiro"]


def test_limite_do_regras_toml(casa_dict: dict[str, Any], montar: Callable[[], Projeto]) -> None:
    _largura(casa_dict, "porta-banheiro", 550)
    assert "porta-banheiro" in _estreitas(montar())
    assert "porta-banheiro" not in _estreitas(
        montar(), {"geral": {"porta_banheiro_largura_min": 500}}
    )


def test_posicao_e_aviso(casa_dict: dict[str, Any], montar: Callable[[], Projeto]) -> None:
    _largura(casa_dict, "porta-banheiro", 550)
    p = next(x for x in checar(montar()) if x.codigo == "porta_estreita")
    assert p.severidade.value == "aviso" and p.pavimento == "terreo" and p.posicao is not None
