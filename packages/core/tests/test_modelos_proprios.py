"""Modelos próprios: o móvel vira modelo sem a posição e volta igual em outro lugar."""

import json
from typing import Any

import pytest
from apoio import CASA

from interiores_core import edicao_moveis as em
from interiores_core.carregar import carregar
from interiores_core.edicao import EdicaoInvalidaError
from interiores_core.modelo import Movel
from interiores_core.modelos_proprios import DO_LUGAR, modelo_do_movel, movel_do_modelo


def _cama() -> Movel:
    dados = json.loads((CASA / "comodos" / "quarto.json").read_text(encoding="utf-8"))
    return Movel.model_validate(next(m for m in dados["moveis"] if m["id"] == "cama"))


def test_modelo_sem_lugar_e_com_as_origens() -> None:
    cama = _cama()
    modelo = modelo_do_movel(cama)
    assert not DO_LUGAR & set(modelo)
    assert modelo["tipo"] == "cama"
    assert modelo["largura"] == cama.largura.model_dump(mode="json", exclude_none=True)
    novo = movel_do_modelo(modelo, "cama-2", (500, 600), 90, "Cama do hóspede")
    assert (novo["id"], novo["centro"], novo["rotacao"], novo["nome"]) == (
        "cama-2", [500, 600], 90, "Cama do hóspede"
    )  # fmt: skip
    assert novo["largura"]["origem"] == cama.largura.origem  # chute continua chute


def test_planejado_vai_junto() -> None:
    m: dict[str, Any] = {
        "id": "gab", "tipo": "sob_medida", "nome": "Gabinete", "centro": [0, 0],
        "largura": {"valor": 800, "origem": "projeto"},
        "profundidade": {"valor": 500, "origem": "projeto"},
        "altura": {"valor": 850, "origem": "projeto"},
        "forma": "arredondado", "raio": {"valor": 60, "origem": "projeto"},
    }  # fmt: skip
    modelo = modelo_do_movel(Movel.model_validate(m))
    assert modelo["forma"] == "arredondado" and modelo["raio"]["valor"] == 60
    assert Movel.model_validate(movel_do_modelo(modelo, "gab-2", (0, 0))).forma == "arredondado"


def test_adicionar_movel_a_partir_do_modelo() -> None:
    c = carregar(CASA)
    modelo = modelo_do_movel(_cama())
    ed = em.adicionar_movel(
        c.projeto, "quarto", c.dados_comodos.get("quarto"), "ignorado", centro=(1500, 1500),
        base=modelo,
    )  # fmt: skip
    novo = next(
        m for m in ed.dados.moveis if m.id not in {x.id for x in c.dados_comodos["quarto"].moveis}
    )
    assert novo.tipo == "cama" and novo.largura == _cama().largura and novo.id.startswith("cama")
    with pytest.raises(EdicaoInvalidaError, match="modelo inválido"):
        em.adicionar_movel(
            c.projeto, "quarto", c.dados_comodos.get("quarto"), "x", centro=(0, 0),
            base={"tipo": "cama"},
        )  # fmt: skip


def _porta(**extra: Any) -> dict[str, Any]:
    m = {"valor": 800, "origem": "trena"}
    return {
        "id": "porta-1", "tipo": "porta", "parede": "p1", "de": "quarto", "para": "sala",
        "distancia_inicio": {"valor": 300, "origem": "trena"}, "largura": m,
        "altura": {"valor": 2100, "origem": "estimada", "obs": "padrão"},
        "folha": "pivotante", "abre_para": "sala", "dobradica": "fim",
        "pivo": {"valor": 150, "origem": "projeto"},
        "guarnicao": {"valor": 50, "origem": "projeto"},
        **extra,
    }  # fmt: skip


def test_porta_vira_modelo_sem_lugar_e_volta_em_outra_parede() -> None:
    from interiores_core.modelo import Porta
    from interiores_core.modelos_proprios import (
        DO_LUGAR_ABERTURA,
        abertura_do_modelo,
        modelo_da_abertura,
    )

    modelo = modelo_da_abertura(Porta.model_validate(_porta()))
    assert not DO_LUGAR_ABERTURA & set(modelo)
    assert modelo["folha"] == "pivotante" and modelo["pivo"]["valor"] == 150
    assert modelo["altura"]["origem"] == "estimada"  # chute continua chute
    nova = abertura_do_modelo(
        modelo, "porta-9", "p4", {"valor": 120, "origem": "projeto"}, de="banho", para="corredor"
    )
    assert (nova["id"], nova["parede"], nova["distancia_inicio"]["valor"]) == ("porta-9", "p4", 120)
    assert (nova["de"], nova["para"], nova["abre_para"]) == ("banho", "corredor", "corredor")
    assert nova["guarnicao"]["valor"] == 50 and nova["dobradica"] == "fim"


def test_janela_e_porta_de_correr_do_modelo() -> None:
    from interiores_core.modelo import Janela, Porta
    from interiores_core.modelos_proprios import abertura_do_modelo, modelo_da_abertura

    janela = Janela.model_validate({
        "id": "j1", "tipo": "janela", "parede": "p1",
        "distancia_inicio": {"valor": 800, "origem": "trena"},
        "largura": {"valor": 1500, "origem": "trena"}, "altura": {"valor": 1200, "origem": "trena"},
        "peitoril": {"valor": 1000, "origem": "trena"}, "abertura": "correr", "folhas": 3,
        "veneziana": True,
    })  # fmt: skip
    nova = abertura_do_modelo(
        modelo_da_abertura(janela), "j2", "p3", {"valor": 0, "origem": "projeto"}
    )
    assert nova["veneziana"] is True and nova["folhas"] == 3 and "de" not in nova
    correr = modelo_da_abertura(
        Porta.model_validate(_porta(folha="embutida", abre_para=None, pivo=None))
    )
    p = abertura_do_modelo(correr, "p2", "p1", {"valor": 0, "origem": "projeto"}, de="a", para="b")
    assert "abre_para" not in p  # embutida não gira


def test_modelo_de_abertura_invalido() -> None:
    from pydantic import ValidationError

    from interiores_core.modelos_proprios import abertura_do_modelo

    with pytest.raises(ValidationError):  # porta sem de/para
        abertura_do_modelo({"tipo": "porta", "largura": {"valor": 800, "origem": "projeto"},
                            "altura": {"valor": 2100, "origem": "projeto"}},
                           "x", "p1", {"valor": 0, "origem": "projeto"})  # fmt: skip
