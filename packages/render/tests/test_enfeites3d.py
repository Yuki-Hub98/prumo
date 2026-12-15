"""Enfeites em 3D: malhas fechadas viradas para fora, dentro das medidas do móvel."""

from __future__ import annotations

import math

import pytest

from interiores_core import catalogo
from interiores_core.modelo import Movel
from interiores_render import enfeites3d
from interiores_render.cena import _Feitio

MODELOS = [
    (i.tipo, m.id)
    for i in catalogo.CATALOGO.values()
    if i.categoria is catalogo.Categoria.ENFEITES
    for m in i.modelos
]


class _CenaFalsa:
    def material(self, nome: str, cor: str, **_: object) -> str:
        return nome


def _volume(malha: enfeites3d.Malha) -> float:
    """Volume com sinal: positivo se as faces estão viradas para fora."""
    v, faces = malha
    total = 0.0
    for f in faces:
        for k in range(1, len(f) - 1):
            a, b, c = v[f[0]], v[f[k]], v[f[k + 1]]
            total += (
                a[0] * (b[1] * c[2] - b[2] * c[1])
                - a[1] * (b[0] * c[2] - b[2] * c[0])
                + a[2] * (b[0] * c[1] - b[1] * c[0])
            )
    return total / 6


@pytest.mark.parametrize("eixo", [enfeites3d.CIMA, enfeites3d.FRENTE, (0.3, -0.2, 1.0)])
def test_torno_fechado_para_fora(eixo: enfeites3d.Vetor3) -> None:
    cilindro = enfeites3d.tornear((10, 20, 30), [(0, 0), (50, 0), (50, 100), (0, 100)], eixo, 64)
    assert _volume(cilindro) == pytest.approx(math.pi * 50**2 * 100, rel=0.01)


@pytest.mark.parametrize(("tipo", "modelo"), MODELOS)
def test_enfeite_dentro_das_medidas(tipo: str, modelo: str) -> None:
    m = Movel.model_validate(catalogo.novo_movel(tipo, "x", (0, 0), modelo))
    f = _Feitio(_CenaFalsa(), m, "mat")  # type: ignore[arg-type]
    enfeites3d.montar(f)
    assert f.pecas
    base = m.elevacao.valor if m.elevacao else 0
    limites = (m.largura.valor / 2, m.profundidade.valor / 2)
    for p in f.pecas:
        x0, y0, z0, x1, y1, z1 = p.caixa
        assert -limites[0] - 2 <= x0 < x1 <= limites[0] + 2, p.nome
        assert -limites[1] - 2 <= y0 <= y1 <= limites[1] + 2, p.nome
        assert base - 1 <= z0 <= z1 <= base + m.altura.valor + 2, p.nome
