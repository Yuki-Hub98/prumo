"""Ar-condicionado e ventiladores: catálogo, partes e símbolo da planta."""

import pytest

from interiores_core import aparelhos, catalogo, tela
from interiores_core.modelo import Movel
from interiores_core.partes import partes_do_movel


def _novo(tipo: str, modelo: str | None = None) -> Movel:
    return Movel.model_validate(catalogo.novo_movel(tipo, "x", (2000, 2000), modelo))


def test_split_fica_no_alto_da_parede() -> None:
    m = _novo("ar_condicionado")
    assert (m.largura.valor, m.profundidade.valor) == (850, 210)
    assert not m.ocupa_piso and m.elevacao is not None
    assert m.elevacao.valor + m.altura.valor <= 2400  # cabe abaixo de um teto de 2,70 m
    assert catalogo.lados_de_uso("ar_condicionado") == ()
    assert partes_do_movel(m) == ("frente",)


def test_ventilador_de_teto_redondo_ate_o_teto() -> None:
    for modelo in ("130", "105"):
        m = _novo("ventilador_teto", modelo)
        assert m.forma == "redondo" and not m.ocupa_piso
        assert m.elevacao is not None and m.elevacao.valor + m.altura.valor == 2700
    assert partes_do_movel(_novo("ventilador_teto")) == ("pas",)


def test_ventilador_de_coluna_no_piso_e_de_parede_no_alto() -> None:
    coluna, parede = _novo("ventilador", "coluna"), _novo("ventilador", "parede")
    assert coluna.ocupa_piso and not parede.ocupa_piso
    assert partes_do_movel(coluna) == ("pas", "grade", "base")


@pytest.mark.parametrize(
    ("tipo", "modelo", "n"),
    [("ar_condicionado", None, 5), ("ventilador_teto", None, 5), ("ventilador", "coluna", 2),
     ("ventilador", "parede", 2)],
)  # fmt: skip
def test_simbolo_na_planta_e_na_tela(tipo: str, modelo: str | None, n: int) -> None:
    m = _novo(tipo, modelo)
    linhas = aparelhos.linhas_planta(m)
    assert len(linhas) == n
    assert len(tela._detalhes_simbolo(m)) == n


def test_pas_do_teto_dentro_do_circulo() -> None:
    m = _novo("ventilador_teto")
    r = aparelhos.raio_pas(m)
    pontos = [p for pl in aparelhos.linhas_ventilador_teto(m) for p in pl]
    assert max(abs(x) for x, _ in pontos) < r and max(abs(y) for _, y in pontos) < r


def test_outros_moveis_sem_simbolo_de_aparelho() -> None:
    assert aparelhos.linhas_planta(_novo("cama")) == []
