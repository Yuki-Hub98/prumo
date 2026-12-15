"""O que se mexe no 3D da tela: porta que abre, gaveta que corre, sofá que estica, luz, água.

A cena sai parada, na posição de sempre (a foto do Blender não muda). Cada peça que se mexe
leva nos ``extras`` a ``acao`` (id) e o ``mov`` (qual movimento dela), e a cena leva a lista
de ações. O visor só interpola: quem sabe onde fica a dobradiça é este lado.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace
from typing import Any, Literal

Vetor = tuple[float, float, float]
Tipo = Literal["abrir", "luz", "fogo", "tela", "agua", "girar"]
"""``abrir``: vai e volta; ``girar``: roda sem parar (ventilador); o resto liga e desliga."""

ABERTURA = 100.0
"""Graus que uma porta de móvel abre."""
NADA: Vetor = (0.0, 0.0, 0.0)
CIMA: Vetor = (0.0, 0.0, 1.0)


@dataclass(frozen=True)
class Movimento:
    """Do desenho parado até o outro estado: giro de ``angulo`` (graus) em volta do ``eixo``
    que passa no ``pivo``, e depois o deslocamento ``vetor`` (mm)."""

    pivo: Vetor = NADA
    eixo: Vetor = CIMA
    angulo: float = 0.0
    vetor: Vetor = NADA


@dataclass(frozen=True)
class Acao:
    id: str
    rotulo: str
    tipo: Tipo = "abrir"
    aberta: bool = False
    """O desenho parado já é o estado aberto/ligado (porta de cômodo, lâmpada)."""
    movimentos: tuple[Movimento, ...] = ()
    pontos: tuple[Vetor, ...] = ()
    """Luz e fogo: onde fica a luz. Água: de onde ela sai."""
    ate: float = 0.0
    """Água: altura (z) onde ela cai."""
    raio: float = 0.0
    """Água: raio do jato (mm)."""
    cor: str | None = None
    extras: dict[str, str] = field(default_factory=dict)

    def levar(
        self, id_: str, ponto: Callable[[Vetor], Vetor], vetor: Callable[[Vetor], Vetor]
    ) -> Acao:
        """A mesma ação em outro referencial (do móvel para o pavimento, do módulo para a
        bancada)."""
        movs = tuple(
            replace(m, pivo=ponto(m.pivo), eixo=vetor(m.eixo), vetor=vetor(m.vetor))
            for m in self.movimentos
        )
        ate = ponto((0.0, 0.0, self.ate))[2]
        return replace(
            self, id=id_, movimentos=movs, pontos=tuple(ponto(p) for p in self.pontos), ate=ate
        )

    def json(self) -> dict[str, Any]:
        def v(p: Iterable[float]) -> list[float]:
            return [round(x, 2) for x in p]

        return {
            "id": self.id,
            "rotulo": self.rotulo,
            "tipo": self.tipo,
            "aberta": self.aberta,
            "movimentos": [
                {"pivo": v(m.pivo), "eixo": v(m.eixo), "angulo": m.angulo, "vetor": v(m.vetor)}
                for m in self.movimentos
            ],
            "pontos": [v(p) for p in self.pontos],
            "ate": round(self.ate, 1),
            "raio": self.raio,
            "cor": self.cor,
            "extras": self.extras,
        }


def dobradica(x: float, y: float, lado: int) -> Movimento:
    """Porta de móvel com a frente em ``y``: ``lado`` 1 = a folha vai da dobradiça para +x."""
    return Movimento(pivo=(x, y, 0.0), angulo=ABERTURA * lado)


def tomba(y: float, z: float, angulo: float = -88.0) -> Movimento:
    """Porta que cai para a frente (forno), ou tampa que sobe (``angulo`` positivo)."""
    return Movimento(pivo=(0.0, y, z), eixo=(1.0, 0.0, 0.0), angulo=angulo)


def corre(dx: float = 0.0, dy: float = 0.0, dz: float = 0.0) -> Movimento:
    return Movimento(vetor=(dx, dy, dz))
