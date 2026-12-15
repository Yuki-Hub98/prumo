"""Enfeites: onde se apoiam, o lugar livre, e o que acontece quando o suporte sai do lugar."""

from __future__ import annotations

from typing import Any

import pytest
from apoio import CASA

from interiores_core import catalogo, enfeites
from interiores_core import edicao_moveis as em
from interiores_core.carregar import carregar
from interiores_core.edicao import EdicaoInvalidaError
from interiores_core.modelo import DadosComodo, Movel, Projeto
from interiores_core.regras import gerais

ENFEITES = [i for i in catalogo.CATALOGO.values() if i.categoria is catalogo.Categoria.ENFEITES]


def _movel(tipo: str, id_: str, centro: tuple[int, int], rotacao: int = 0, **kw: Any) -> Movel:
    modelo = kw.pop("modelo", None)
    return Movel.model_validate(
        {**catalogo.novo_movel(tipo, id_, centro, modelo, rotacao, None), **kw}
    )


def test_todo_enfeite_tem_lugar_e_modelo_padrao() -> None:
    assert {i.lugar for i in ENFEITES} == {"apoio", "parede"}
    for item in ENFEITES:
        padrao = item.modelo(item.modelo_padrao)
        assert (padrao.elevacao is not None) == (item.lugar == "parede"), item.tipo


def test_superficies_da_mesa_e_do_sofa() -> None:
    mesa = _movel("mesa", "mesa", (0, 0))
    (s,) = enfeites.superficies(mesa)
    assert (s.nome, s.z, s.vao) == ("em cima", mesa.altura.valor, None)
    assert enfeites.superficies(_movel("sofa", "sofa", (0, 0))) == []


def test_nichos_iluminados_seguram_enfeite_que_cabe() -> None:
    coluna = _movel("nicho_iluminado", "nichos", (1000, 1000), 90)
    niveis = enfeites.superficies(coluna)
    assert len(niveis) >= 2 and niveis[0].z > niveis[-1].z
    taca = _movel("taca", "taca", (0, 0))
    centro = enfeites.lugar_livre(coluna, niveis[0], taca, [coluna])
    posta = _movel("taca", "taca", centro, 90,
                   elevacao={"valor": round(niveis[0].z), "origem": "estimada"})  # fmt: skip
    achada = enfeites.superficie_de(coluna, posta)
    assert achada is not None and achada.nome == niveis[0].nome
    alto = _movel("vaso_decorativo", "v", (0, 0), modelo="piso")
    with pytest.raises(ValueError, match="não cabe"):
        enfeites.lugar_livre(coluna, niveis[0], alto, [coluna])


def test_lugar_livre_desvia_do_que_ja_esta_em_cima() -> None:
    mesa = _movel("mesa", "mesa", (2000, 2000))
    (s,) = enfeites.superficies(mesa)
    postos: list[Movel] = [mesa]
    for i in range(3):
        prato = _movel("prato", f"p{i}", (0, 0))
        centro = enfeites.lugar_livre(mesa, s, prato, postos)
        postos.append(_movel("prato", f"p{i}", centro,
                             elevacao={"valor": round(s.z), "origem": "estimada"}))  # fmt: skip
    pratos = [enfeites.geometria.poligono_movel(p) for p in postos[1:]]
    assert all(a.intersection(b).area < 1 for i, a in enumerate(pratos) for b in pratos[i + 1 :])


@pytest.fixture
def projeto_casa() -> tuple[Projeto, DadosComodo]:
    c = carregar(CASA)
    return c.projeto, c.dados_comodos["quarto"]


def test_apoiar_mover_junto_e_sobrar_no_ar(projeto_casa: tuple[Projeto, DadosComodo]) -> None:
    proj, dados = projeto_casa
    r = em.adicionar_movel(proj, "quarto", dados, "mesa", id_="mesa", centro=(1500, 1500))
    r = em.adicionar_movel(proj, "quarto", r.dados, "vaso_decorativo", id_="vaso",
                           sobre=("mesa", 0))  # fmt: skip
    por_id = {m.id: m for m in r.dados.moveis}
    vaso, mesa = por_id["vaso"], por_id["mesa"]
    assert vaso.elevacao is not None and vaso.elevacao.origem == "estimada"
    assert vaso.elevacao.valor == mesa.altura.valor
    r = em.mover_movel(proj, "quarto", r.dados, "mesa", centro=(1500, 1700), rotacao=90)
    depois = {m.id: m for m in r.dados.moveis}
    dx, dy = vaso.centro[0] - 1500, vaso.centro[1] - 1500
    assert depois["vaso"].centro == (1500 - dy, 1700 + dx)
    assert depois["vaso"].rotacao == (vaso.rotacao + 90) % 360
    assert "enfeite_no_ar" not in {p.codigo for p in r.problemas}
    r = em.remover_movel(proj, "quarto", r.dados, "mesa")
    assert "enfeite_no_ar" in {p.codigo for p in r.problemas}


def test_apoio_invalido(projeto_casa: tuple[Projeto, DadosComodo]) -> None:
    proj, dados = projeto_casa
    with pytest.raises(EdicaoInvalidaError, match="não tem onde apoiar"):
        em.adicionar_movel(proj, "quarto", dados, "taca", sobre=("cama", 0))
    with pytest.raises(EdicaoInvalidaError, match="informe a posição"):
        em.adicionar_movel(proj, "quarto", dados, "taca", sobre=("cama", 0), centro=(1, 1))


def test_regra_registrada() -> None:
    assert gerais.enfeite_no_ar in gerais.REGRAS


def test_pendurar_desvia_da_porta_e_avisa_se_arrastar_para_ela(
    projeto_casa: tuple[Projeto, DadosComodo],
) -> None:
    proj, dados = projeto_casa
    pav = proj.pavimento_do_comodo("quarto")
    assert pav is not None
    porta = next(a for a in pav.aberturas if a.id == "porta-banheiro")
    r = em.adicionar_movel(proj, "quarto", dados, "relogio_parede", id_="r",
                           parede=porta.parede, distancia=None)  # fmt: skip
    relogio = next(m for m in r.dados.moveis if m.id == "r")
    assert enfeites.vao_atras(pav, relogio) is None
    assert relogio.elevacao is not None
    r = em.alterar_movel(proj, "quarto", r.dados, "r",
                         {"elevacao": {"valor": 1000, "origem": "projeto"}})  # fmt: skip
    r = em.mover_movel(proj, "quarto", r.dados, "r", parede=porta.parede,
                       distancia=porta.distancia_inicio.valor)  # fmt: skip
    assert "enfeite_no_vao" in {p.codigo for p in r.problemas}
