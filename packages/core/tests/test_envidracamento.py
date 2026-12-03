"""Envidraçamento (varanda de vidro) e a porta de correr que abre no meio."""

from collections.abc import Callable
from typing import Any

import pytest
from apoio import item, pav

from interiores_core import edicao, envidracamento, geometria, tela, tinta
from interiores_core.edicao import EdicaoInvalidaError
from interiores_core.modelo import Envidracamento, Janela, Projeto
from interiores_core.validacao import validar


def M(v: int, origem: str = "estimada") -> dict[str, Any]:  # noqa: N802 - atalho de Medida
    return {"valor": v, "origem": origem}


# p6: parede da esquerda do quarto (x 0, y 2635 → 0), sem aberturas nem instalações
ENV: dict[str, Any] = {
    "id": "env-1",
    "tipo": "envidracamento",
    "parede": "p6",
    "distancia_inicio": M(75),
    "largura": M(2485),
}


def _com(montar: Callable[[], Projeto], **campos: Any) -> Projeto:
    return edicao.adicionar_estrutura(montar(), "terreo", {**ENV, **campos}).projeto


def _codigos(p: Projeto) -> set[str]:
    return {x.codigo for x in validar(p)}


def test_padroes_e_folhas_automaticas(montar: Callable[[], Projeto]) -> None:
    e = _com(montar).pavimentos[0].envidracamento("env-1")
    assert isinstance(e, Envidracamento)
    assert (e.guarda_corpo, e.recolhe, e.altura_base) == ("vidro", "inicio", 1100)
    assert e.n_folhas == 4  # 2485 / 700
    assert len(envidracamento.folhas(e)) == 4
    assert envidracamento.folhas(e)[-1][1] == pytest.approx(2485)


def test_vira_vao_do_piso_ao_teto_ou_acima_da_mureta(montar: Callable[[], Projeto]) -> None:
    pv = _com(montar).pavimentos[0]
    vao = next(v for v in pv.vaos() if v.id == "env-1")
    assert isinstance(vao, Janela)
    assert (vao.peitoril.valor, vao.altura.valor) == (0, pv.pe_direito.valor)
    assert [a.id for a in pv.aberturas] == [a.id for a in pv.vaos()][:-1]  # aberturas intactas

    mureta = _com(montar, guarda_corpo="alvenaria", altura_guarda_corpo=M(1000, "projeto"))
    vao = next(v for v in mureta.pavimentos[0].vaos() if v.id == "env-1")
    assert vao.peitoril.valor == 1000
    assert vao.peitoril.valor + vao.altura.valor == mureta.pavimentos[0].pe_direito.valor

    sem = _com(montar, guarda_corpo="nenhum").pavimentos[0].envidracamento("env-1")
    assert sem is not None and sem.altura_base == 0


def test_poligono_e_simbolo_na_planta(montar: Callable[[], Projeto]) -> None:
    pv = _com(montar, recolhe="ambos", folhas=4).pavimentos[0]
    e = pv.envidracamento("env-1")
    assert e is not None
    g = geometria.poligono_estrutura(pv, e)
    assert g is not None
    assert g.bounds == pytest.approx((-75, 75, 75, 2560))
    linhas = envidracamento.linhas_planta(pv, e)
    # 2 do vidro + 3 juntas + 2 setas (traço + ponta cada)
    assert len(linhas) == 2 + 3 + 4
    est = next(x for x in tela.pavimento_para_tela(pv).estrutura if x.id == "env-1")
    assert est.tipo == "envidracamento" and len(est.linhas) == len(linhas)


def test_alterar_e_remover(montar: Callable[[], Projeto]) -> None:
    r = edicao.alterar_estrutura(
        _com(montar), "terreo", "env-1", {"guarda_corpo": "nenhum", "folhas": 3}
    )
    e = r.projeto.pavimentos[0].envidracamento("env-1")
    assert e is not None and (e.guarda_corpo, e.n_folhas) == ("nenhum", 3)
    with pytest.raises(EdicaoInvalidaError):
        edicao.alterar_estrutura(r.projeto, "terreo", "env-1", {"espessura": M(100)})
    sem = edicao.remover_estrutura(r.projeto, "terreo", "env-1").projeto
    assert sem.pavimentos[0].envidracamento("env-1") is None


def test_mureta_desenha_as_faces(montar: Callable[[], Projeto]) -> None:
    vidro = _com(montar).pavimentos[0]
    mureta = _com(montar, guarda_corpo="alvenaria").pavimentos[0]
    ev, em = vidro.envidracamento("env-1"), mureta.envidracamento("env-1")
    assert ev is not None and em is not None
    n_vidro = len(envidracamento.linhas_planta(vidro, ev))
    assert len(envidracamento.linhas_planta(mureta, em)) == n_vidro + 2


def test_validacao(montar: Callable[[], Projeto]) -> None:
    assert not _codigos(_com(montar)) & {"aberturas_sobrepostas", "abertura_fora_da_parede"}
    # passa da parede (p6 tem 2635)
    assert "abertura_fora_da_parede" in _codigos(_com(montar, largura=M(2600)))
    # em cima da janela do quarto (p1, de 1000 a 2500)
    assert "aberturas_sobrepostas" in _codigos(_com(montar, parede="p1", distancia_inicio=M(0)))
    # mesmo id de uma abertura: a edição recusa
    with pytest.raises(EdicaoInvalidaError, match="janela-quarto"):
        _com(montar, id="janela-quarto")
    # parede que não existe: também recusa
    with pytest.raises(EdicaoInvalidaError, match="nao-tem"):
        _com(montar, parede="nao-tem")


def test_ponto_de_instalacao_no_vao(
    casa_dict: dict[str, Any], montar: Callable[[], Projeto]
) -> None:
    item(pav(casa_dict)["instalacoes"], "tomada-cama-esq").update(
        parede="p6", posicao=[0, 850], comodo="quarto"
    )
    problemas = [x for x in validar(_com(montar)) if x.codigo == "instalacao_no_vao"]
    assert len(problemas) == 1 and "envidraçamento 'env-1'" in problemas[0].mensagem
    # a 30 cm, fica na mureta (de 1,10 m): ali tem parede
    assert "instalacao_no_vao" not in _codigos(_com(montar, guarda_corpo="alvenaria"))


def test_tinta_tira_a_parede_do_vao(montar: Callable[[], Projeto]) -> None:
    def area_quarto(p: Projeto) -> float:
        return sum(s.area_m2 for s in tinta.superficies(p.pavimentos[0]) if s.comodo == "quarto")

    sem, com = area_quarto(montar()), area_quarto(_com(montar))
    assert sem - com == pytest.approx(2.485 * 2.6, abs=0.3)


def test_dividir_e_remover_parede_levam_o_envidracamento(montar: Callable[[], Projeto]) -> None:
    p = _com(montar, distancia_inicio=M(1500), largura=M(1000))  # de 1500 a 2500 na p6
    dividido = edicao.dividir_parede(p, "terreo", "p6", 1200, "p6b").projeto
    e = dividido.pavimentos[0].envidracamento("env-1")
    assert e is not None and (e.parede, e.distancia_inicio.valor) == ("p6b", 300)
    with pytest.raises(EdicaoInvalidaError, match="env-1"):
        edicao.dividir_parede(p, "terreo", "p6", 2000)
    with pytest.raises(EdicaoInvalidaError, match="env-1"):
        edicao.remover_parede(p, "terreo", "p6")
    sem = edicao.remover_parede(p, "terreo", "p6", cascata=True).projeto
    assert sem.pavimentos[0].envidracamento("env-1") is None


def test_porta_de_correr_que_abre_no_meio(
    casa_dict: dict[str, Any], montar: Callable[[], Projeto]
) -> None:
    porta = item(pav(casa_dict)["aberturas"], "porta-quarto")  # p3, 1405 de comprimento
    porta.update(folha="correr_central", estilo="temperado", largura=M(500))
    porta.pop("abre_para", None)
    porta.pop("dobradica", None)

    def avisos() -> list[str]:
        return [x.mensagem for x in validar(montar()) if x.codigo == "porta_correr_sem_parede"]

    assert avisos() == []  # de 300 a 800: 300 antes e 605 depois, cada folha corre 250
    porta["distancia_inicio"] = M(100)
    assert len(avisos()) == 1 and "lado do início" in avisos()[0]
    # na p1, logo depois da janela (até 2500): a folha do início bateria nela
    porta.update(parede="p1", distancia_inicio=M(2600), largura=M(400))
    assert len(avisos()) == 1 and "lado do início" in avisos()[0]


def test_sacada_aberta_so_guarda_corpo(montar: Callable[[], Projeto]) -> None:
    """Sacada aberta: sem folhas nem setas; o guarda-corpo de vidro com os montantes."""
    pv = _com(montar, em_cima="aberto").pavimentos[0]
    e = pv.envidracamento("env-1")
    assert e is not None and e.n_folhas == 0 and envidracamento.folhas(e) == []
    assert e.n_paineis_guarda_corpo == 2  # 2485 / 1200
    xs = envidracamento.montantes(e)
    assert len(xs) == 3 and xs[0] == pytest.approx(20) and xs[-1] == pytest.approx(2465)
    linhas = envidracamento.linhas_planta(pv, e)
    assert len(linhas) == 2 + 3  # vidro do guarda-corpo + um quadrado por montante
    vao = next(v for v in pv.vaos() if v.id == "env-1")  # a parede some do piso ao teto
    assert isinstance(vao, Janela) and vao.peitoril.valor == 0
    # mureta: sem vidro nem montantes, só as faces dela
    m = _com(montar, em_cima="aberto", guarda_corpo="alvenaria").pavimentos[0]
    em = m.envidracamento("env-1")
    assert em is not None and envidracamento.montantes(em) == []
    assert len(envidracamento.linhas_planta(m, em)) == 2


def test_sacada_aberta_avisa_sem_protecao(montar: Callable[[], Projeto]) -> None:
    assert not _codigos(_com(montar, em_cima="aberto")) & {
        "sacada_sem_guarda_corpo",
        "guarda_corpo_baixo",
    }
    assert "sacada_sem_guarda_corpo" in _codigos(
        _com(montar, em_cima="aberto", guarda_corpo="nenhum")
    )
    baixo = _com(montar, em_cima="aberto", altura_guarda_corpo=M(900, "projeto"))
    assert "guarda_corpo_baixo" in _codigos(baixo)
    # com o vidro retrátil fechando em cima, guarda-corpo baixo não é aviso
    assert "guarda_corpo_baixo" not in _codigos(_com(montar, altura_guarda_corpo=M(900)))
