"""Paredes vistas de frente, para a tela."""

from pathlib import Path

import pytest

from interiores_cad.tela import elevacoes, lado
from interiores_core.carregar import ProjetoCarregado, carregar


@pytest.fixture(scope="module")
def casa() -> ProjetoCarregado:
    return carregar(Path(__file__).resolve().parents[3] / "projetos" / "casa-varanda")


def test_um_botao_por_parede_na_ordem_do_3d(casa: ProjetoCarregado) -> None:
    cozinha = elevacoes(casa, "cozinha")
    assert [e.titulo for e in cozinha] == ["Frente", "Fundo", "Esquerda", "Direita"]
    # sala em L: o lado com duas paredes ganha número
    sala = elevacoes(casa, "sala")
    assert [e.titulo for e in sala] == [
        "Frente", "Fundo 1", "Fundo 2", "Esquerda", "Direita 1", "Direita 2",
    ]  # fmt: skip
    assert len({e.id for e in sala}) == len(sala)


def test_lado_e_o_mesmo_do_3d() -> None:
    assert lado((0, 1)) == "frente"  # do lado de baixo da planta, olhando para cima
    assert lado((-1, 0)) == "direita"
    assert lado((0.9, 0.2)) == "esquerda"  # parede torta: o lado mais parecido


def test_desenho_tem_moveis_aberturas_e_cotas(casa: ProjetoCarregado) -> None:
    (frente, *_) = elevacoes(casa, "varanda")
    assert {"PAREDE", "ABERTURA", "MOVEL"} <= {f.camada for f in frente.formas}
    assert "porta-varanda" in {t.texto for t in frente.textos}
    assert {frente.largura, 2700, 1500, 2100} <= {c.valor for c in frente.cotas}
    # cota vai à parte, para a tela escrever na unidade da pessoa
    assert "8500" not in {t.texto for t in frente.textos}
    # toda marca sem nome no desenho é explicada, e o carimbo não vem junto
    marcas = {t.texto for t in frente.textos if t.texto[:1] == "m" and t.texto[1:].isdigit()}
    assert marcas == {m.split()[0] for m in frente.marcas}
    assert not any("PRELIMINAR" in t.texto for t in frente.textos)
    (x0, y0), (x1, y1) = frente.limites
    for f in frente.formas:
        assert all(x0 <= x <= x1 and y0 <= y <= y1 for x, y in f.pontos)


def test_comodo_que_nao_existe(casa: ProjetoCarregado) -> None:
    with pytest.raises(KeyError):
        elevacoes(casa, "nada")
