"""Pisos, revestimentos de parede e forros: áreas, compra, tinta, edição e checagens."""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from interiores_core import edicao, geometria, revestimentos, tinta
from interiores_core.modelo import Comodo, Projeto, Revestimento
from interiores_core.regras import checar


def med(v: int) -> dict[str, Any]:
    return {"valor": v, "origem": "projeto"}


PLACA = {"tipo": "porcelanato", "comprimento": med(600), "largura": med(600)}


def projeto(**comodo: Any) -> Projeto:
    """Cômodo de 3 × 2 m (útil), porta de 800 × 2100 em p1 e janela 1000 × 1000 em p3."""
    esp = med(100)
    cantos = [(0, 0), (3100, 0), (3100, 2100), (0, 2100)]
    paredes = [
        {"id": f"p{i + 1}", "inicio": a, "fim": cantos[(i + 1) % 4], "espessura": esp,
         "lado_a": "banho", "lado_b": "externo"}
        for i, a in enumerate(cantos)
    ]  # fmt: skip
    return Projeto.model_validate({
        "schema_version": 1, "projeto": "t", "imovel": {"tipo": "casa"},
        "pavimentos": [{
            "id": "terreo", "cota_piso": med(0), "pe_direito": med(2700), "rodape": med(100),
            "paredes": paredes,
            "aberturas": [
                {"id": "porta", "tipo": "porta", "parede": "p1", "distancia_inicio": med(1000),
                 "largura": med(800), "altura": med(2100), "de": "banho", "para": "externo"},
                {"id": "j", "tipo": "janela", "parede": "p3", "distancia_inicio": med(1000),
                 "largura": med(1000), "altura": med(1000), "peitoril": med(1100)},
            ],
            "comodos": [{"id": "banho", "nome": "Banho", "tipo": "quarto",
                         "paredes": ["p1", "p2", "p3", "p4"], **comodo}],
        }],
    })  # fmt: skip


def area(p: Projeto) -> float:
    pav = p.pavimentos[0]
    return sum(f.area_m2 for f in revestimentos.faces(pav, pav.comodos[0]))


def test_parede_revestida_desconta_os_vaos() -> None:
    inteiro = (2 * 3 + 2 * 2) * 2.7
    assert area(projeto(revestimentos=[PLACA])) == pytest.approx(inteiro - 0.8 * 2.1 - 1.0)


def test_meia_parede_e_faixa() -> None:
    meia = projeto(revestimentos=[{**PLACA, "ate": med(1500)}])
    assert area(meia) == pytest.approx(10 * 1.5 - 0.8 * 1.5 - 1.0 * 0.4)
    faixa = projeto(revestimentos=[{**PLACA, "parede": "p2", "de": med(900), "ate": med(1500)}])
    assert area(faixa) == pytest.approx(2 * 0.6)


def test_parede_propria_vale_mais_que_as_demais() -> None:
    p = projeto(revestimentos=[PLACA, {**PLACA, "parede": "p2", "ate": med(1000)}])
    c = p.pavimentos[0].comodos[0]
    altura = {f.parede: f.retangulos[-1].z1 for f in revestimentos.faces(p.pavimentos[0], c)}
    assert altura == {"p1": 2700, "p2": 1000, "p3": 2700, "p4": 2700}


def test_vao_no_lugar_certo_da_face_nos_dois_sentidos() -> None:
    """A parede pode ter sido desenhada ao contrário da volta do cômodo."""
    p = projeto(revestimentos=[{**PLACA, "parede": "p1", "ate": med(1000)}])
    d = p.model_dump(mode="json", exclude_none=True)
    w = d["pavimentos"][0]["paredes"][0]
    w["inicio"], w["fim"], w["lado_a"], w["lado_b"] = w["fim"], w["inicio"], "externo", "banho"
    virado = Projeto.model_validate(d)
    for q, esperado in ((p, [(0, 950), (1750, 3000)]), (virado, [(0, 1250), (2050, 3000)])):
        (f,) = revestimentos.faces(q.pavimentos[0], q.pavimentos[0].comodos[0])
        assert f.p[0] < f.q[0]
        assert [(r.s0, r.s1) for r in f.retangulos] == esperado


def test_quantidade_para_comprar() -> None:
    p = projeto(revestimento_piso=PLACA, forro={"tipo": "pvc", "rebaixo": med(100)})
    q = revestimentos.quantidades(p.pavimentos[0])
    piso, forro = q.compras
    assert piso.area_m2 == pytest.approx(6.0)
    assert piso.comprar_m2 == pytest.approx(6.6)
    assert (piso.pecas, piso.caixa_estimada) == (19, True)
    assert piso.caixa_m2 == pytest.approx(2.16)  # 6 peças de 60 × 60
    assert piso.caixas == 4
    assert (forro.pecas, forro.caixas) == (None, None)
    rotulo = projeto(revestimento_piso={**PLACA, "caixa_m2": 1.44, "assentamento": "diagonal"})
    c = revestimentos.quantidades(rotulo.pavimentos[0], {"revestimento": {"diagonal": 20}})
    assert (c.compras[0].caixas, c.compras[0].caixa_estimada) == (5, False)


def test_mesmo_produto_soma_em_uma_compra_so() -> None:
    p = projeto(revestimento_piso=PLACA, revestimentos=[{**PLACA, "ate": med(1000)}])
    q = revestimentos.quantidades(p.pavimentos[0])
    assert len(q.itens) == 5
    (compra,) = q.compras
    assert compra.area_m2 == pytest.approx(6 + 10 - 0.8)


def test_tinta_nao_conta_o_que_esta_coberto() -> None:
    def pintar(**comodo: Any) -> dict[str, float]:
        return {s.nome: s.area_m2 for s in tinta.superficies(projeto(**comodo).pavimentos[0])}

    nada = pintar()
    toda = pintar(revestimentos=[PLACA], forro={"tipo": "madeira", "rebaixo": med(100)})
    assert {"Paredes", "Teto", "Rodapé"} <= set(nada)
    assert not {"Paredes", "Teto", "Rodapé"} & set(toda)
    meia = pintar(revestimentos=[{**PLACA, "ate": med(1500)}])
    assert meia["Paredes"] == pytest.approx(10 * 1.2 - 0.8 * 0.6 - 0.6)
    gesso = pintar(forro={"tipo": "gesso", "rebaixo": med(200)})
    assert nada["Paredes"] - gesso["Paredes"] == pytest.approx(10 * 0.2)
    assert gesso["Teto"] == pytest.approx(6.0)


def test_forro_altura_e_sanca() -> None:
    p = projeto(forro={"tipo": "gesso", "borda": "sanca", "rebaixo": med(150)})
    pav = p.pavimentos[0]
    c = pav.comodos[0]
    assert revestimentos.altura_forro(pav, c) == 2550
    util = geometria.maior_poligono(geometria.poligono_util(pav, c))  # type: ignore[arg-type]
    assert util is not None and c.forro is not None
    moldura = revestimentos.area_rebaixada(c.forro, util)
    assert moldura is not None
    assert moldura.area == pytest.approx(6e6 - 2100 * 1100)
    assert revestimentos.miolo_da_sanca(util.buffer(-450)) is None  # estreito: forro inteiro


def test_checagens_do_forro() -> None:
    p = projeto(forro={"tipo": "gesso", "rebaixo": med(700)})
    codigos = {x.codigo: x for x in checar(p)}
    assert {"forro_baixo", "abertura_no_forro"} <= set(codigos)
    assert "forro_baixo" not in {
        x.codigo for x in checar(projeto(forro={"tipo": "pvc", "rebaixo": med(100)}))
    }


@pytest.mark.parametrize(
    "campos",
    [
        {"revestimento_piso": {"tipo": "porcelanato"}},
        {"revestimentos": [PLACA, PLACA]},
        {"revestimentos": [{**PLACA, "de": med(900), "ate": med(800)}]},
        {"forro": {"tipo": "pvc", "rebaixo": med(100), "borda": "sanca"}},
    ],
)
def test_recusa_o_que_nao_faz_sentido(campos: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        projeto(**campos)


def test_cimento_nao_tem_peca() -> None:
    assert Revestimento.model_validate({"tipo": "cimento"}).largura is None


def test_edicao_escolhe_e_acompanha_as_paredes() -> None:
    p = projeto()
    e = edicao.alterar_comodo(
        p, "terreo", "banho",
        {"revestimento_piso": PLACA, "revestimentos": [{**PLACA, "parede": "p2"}]},
    )  # fmt: skip
    c = e.projeto.pavimentos[0].comodos[0]
    assert c.revestimento_piso is not None
    dividido = edicao.dividir_parede(e.projeto, "terreo", "p2", 1000).projeto
    c = dividido.pavimentos[0].comodos[0]
    assert [r.parede for r in c.revestimentos or []] == ["p2", c.paredes[2]]
    tirado = edicao.alterar_comodo(dividido, "terreo", "banho", {"revestimento_piso": None})
    assert tirado.projeto.pavimentos[0].comodos[0].revestimento_piso is None


def test_comodo_sem_acabamento_exporta_igual_a_antes() -> None:
    d = projeto().pavimentos[0].comodos[0].model_dump(mode="json", exclude_none=True)
    assert set(d) == {"id", "nome", "tipo", "paredes"}
    assert Comodo.model_validate(d).forro is None
