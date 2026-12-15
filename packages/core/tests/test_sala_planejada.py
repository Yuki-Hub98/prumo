"""Sofá-cama retrátil e planejados prontos da sala."""

from __future__ import annotations

import pytest

from interiores_core import catalogo, planejado, sala_planejada
from interiores_core.modelo import Movel
from interiores_core.partes import partes_do_movel


def _movel(tipo: str, modelo: str, **medidas: int) -> Movel:
    return Movel.model_validate(catalogo.novo_movel(tipo, "x", (0, 0), modelo, medidas=medidas))


def test_pontas_esticadas_e_meio_recolhido() -> None:
    s = sala_planejada.sofa_cama(_movel("sofa", "sofa_cama_3"))
    assert [a.esticado for a in s.assentos] == [True, False, True]
    assert s.assentos[0].frente == 600 and s.assentos[1].frente == s.corpo == 300


def test_aberto_estica_todos() -> None:
    s = sala_planejada.sofa_cama(_movel("sofa", "sofa_cama_3_aberto"))
    assert all(a.esticado and a.frente == 850 for a in s.assentos)


def test_fechado_nao_passa_do_corpo() -> None:
    m = _movel("sofa", "sofa_cama_3", profundidade=900)
    assert not any(a.esticado for a in sala_planejada.sofa_cama(m).assentos)


def test_so_o_sofa_cama_tem_linhas_proprias() -> None:
    assert sala_planejada.linhas_planta(_movel("sofa", "3_lugares")) == []
    assert sala_planejada.linhas_planta(_movel("sofa", "sofa_cama_3"))


@pytest.mark.parametrize("par", sorted(sala_planejada.PLANEJADOS_PRONTOS))
@pytest.mark.parametrize("largura", [1500, 1900, 2300, 2600])
def test_planejado_pronto_fecha_em_varias_larguras(par: tuple[str, str], largura: int) -> None:
    r = planejado.calcular(_movel(*par, largura=largura))
    tipos = {x.tipo for x in r.layout}
    assert {"porta", "gaveta", "nicho", "prateleira"} <= tipos


def test_atras_do_sofa_fica_sobre_pes() -> None:
    """Pés no lugar do rodapé: a lateral começa acima deles e não há peça de rodapé."""
    m = _movel("aparador", "atras_sofa")
    r = planejado.calcular(m)
    assert "pes" in partes_do_movel(m)
    assert not [p for p in r.pecas if p.nome == "Rodapé"]
    assert next(p for p in r.pecas if p.nome == "Lateral").comprimento == 550
    laterais = [x for x in r.layout if x.tipo == "lateral"]
    assert all(x.y == 100 and x.y + x.altura == 650 for x in laterais)
    assert sum(x.tipo == "porta" for x in r.layout) == 3  # uma folha e um par


def test_sem_pes_o_rodape_continua() -> None:
    r = planejado.calcular(_movel("rack", "tv_portas"))
    assert [p for p in r.pecas if p.nome == "Rodapé"]
    assert next(p for p in r.pecas if p.nome == "Lateral").comprimento == 500
