"""Elevações do cômodo para a tela: o mesmo desenho do PDF (:mod:`interiores_cad.vistas`), em
formas simples. A tela pinta com as cores do tema e escreve as cotas na unidade da pessoa."""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field
from typing import Literal

from ezdxf.entities.boundary_paths import PolylinePath
from ezdxf.entities.circle import Circle
from ezdxf.entities.hatch import Hatch
from ezdxf.entities.line import Line
from ezdxf.entities.lwpolyline import LWPolyline
from ezdxf.entities.text import Text

from interiores_cad.estilo import TRACEJADO
from interiores_cad.vistas import EXTENSAO, Vetor, _Desenhista, vistas_do_comodo
from interiores_core.carregar import ProjetoCarregado

Lado = Literal["frente", "fundo", "esquerda", "direita"]

_OLHAR: dict[Lado, Vetor] = {
    "frente": (0, 1),
    "fundo": (0, -1),
    "esquerda": (1, 0),
    "direita": (-1, 0),
}
"""Para onde se olha em cada botão, igual às vistas prontas do 3D (Frente = do lado de baixo
da planta para cima)."""


@dataclass(frozen=True)
class FormaTela:
    camada: str
    pontos: list[Vetor]
    fechada: bool = False
    cheia: bool = False
    tracejada: bool = False


@dataclass(frozen=True)
class CirculoTela:
    camada: str
    centro: Vetor
    raio: float


@dataclass(frozen=True)
class TextoTela:
    camada: str
    texto: str
    ponto: Vetor
    altura: float
    """Altura da letra maiúscula, em mm do imóvel."""
    rotacao: float
    ancora: Literal["inicio", "meio", "fim"]


@dataclass(frozen=True)
class CotaTela:
    inicio: Vetor
    fim: Vetor
    """Pontas já na linha de cota."""
    valor: int


@dataclass(frozen=True)
class ElevacaoTela:
    """Uma parede vista de dentro do cômodo. mm, x para a direita e y para cima, piso em 0."""

    id: str
    lado: Lado
    titulo: str
    """``Frente``, ou ``Frente 1``, ``Frente 2`` quando há mais de uma parede desse lado."""
    largura: int
    limites: tuple[Vetor, Vetor]
    altura_texto: float
    """Altura dos números das cotas."""
    formas: list[FormaTela] = field(default_factory=list)
    circulos: list[CirculoTela] = field(default_factory=list)
    textos: list[TextoTela] = field(default_factory=list)
    cotas: list[CotaTela] = field(default_factory=list)
    marcas: list[str] = field(default_factory=list)
    """Móveis pequenos demais para o nome: ``m1 Cuba h910``."""


def lado(olhar: Vetor) -> Lado:
    """O lado do 3D mais parecido (parede torta cai no mais próximo)."""
    return max(_OLHAR, key=lambda k: olhar[0] * _OLHAR[k][0] + olhar[1] * _OLHAR[k][1])


def elevacoes(carregado: ProjetoCarregado, comodo: str) -> list[ElevacaoTela]:
    """As paredes do cômodo, na ordem dos botões: frente, fundo, esquerda, direita."""
    pav = carregado.projeto.pavimento_do_comodo(comodo)
    c = pav.comodo(comodo) if pav else None
    if pav is None or c is None:
        raise KeyError(f"cômodo '{comodo}' não existe no projeto")
    ordem = list(_OLHAR)
    vistas = sorted(
        (v for v in vistas_do_comodo(pav, c) if v.elevacao),
        key=lambda v: ordem.index(lado(v.olhar)),
    )
    quantas = Counter(lado(v.olhar) for v in vistas)
    feitas: Counter[Lado] = Counter()
    saida = []
    for i, v in enumerate(vistas):
        onde = lado(v.olhar)
        feitas[onde] += 1
        numero = f" {feitas[onde]}" if quantas[onde] > 1 else ""
        pe = (c.pe_direito or pav.pe_direito).valor
        # letra proporcional à parede: legível com o desenho inteiro na tela
        escala = max(10, round(max(v.comprimento / 180, pe / 90)))
        d = _Desenhista(carregado, pav, c, v, escala)
        d.conteudo()
        saida.append(_para_tela(d, f"{i}-{v.nome}", onde, f"{onde.capitalize()}{numero}"))
    return saida


def _para_tela(d: _Desenhista, id_: str, onde: Lado, titulo: str) -> ElevacaoTela:
    e = ElevacaoTela(
        id=id_,
        lado=onde,
        titulo=titulo,
        largura=round(d.vista.comprimento - 2 * EXTENSAO),
        limites=((-d.mm(13), -d.mm(15)), (d.vista.comprimento + d.mm(13), d.pe + d.mm(12))),
        altura_texto=d.mm(2),
        marcas=d.marcas,
    )
    for x in d.msp:
        camada = x.dxf.layer
        tracejada = x.dxf.get("linetype") == TRACEJADO
        if isinstance(x, Line):
            a, b = x.dxf.start, x.dxf.end
            e.formas.append(FormaTela(camada, [(a.x, a.y), (b.x, b.y)], tracejada=tracejada))
        elif isinstance(x, LWPolyline):
            pontos = [(float(p[0]), float(p[1])) for p in x.get_points("xy")]
            e.formas.append(FormaTela(camada, pontos, bool(x.closed), tracejada=tracejada))
        elif isinstance(x, Hatch):
            for caminho in x.paths:
                if not isinstance(caminho, PolylinePath):
                    continue
                pontos = [(float(p[0]), float(p[1])) for p in caminho.vertices]
                e.formas.append(FormaTela(camada, pontos, True, cheia=True))
        elif isinstance(x, Circle):
            centro = x.dxf.center
            e.circulos.append(CirculoTela(camada, (centro.x, centro.y), x.dxf.radius))
        elif isinstance(x, Text):
            alinhar, p, _ = x.get_placement()
            nome = alinhar.name
            ancora: Literal["inicio", "meio", "fim"] = (
                "inicio" if nome.endswith("LEFT") else "fim" if nome.endswith("RIGHT") else "meio"
            )
            e.textos.append(
                TextoTela(camada, x.dxf.text, (p.x, p.y), x.dxf.height, x.dxf.rotation, ancora)
            )
    for p1, p2, base in d.cotas:
        deitada = abs(p2[1] - p1[1]) < 1e-6
        a = (p1[0], base[1]) if deitada else (base[0], p1[1])
        b = (p2[0], base[1]) if deitada else (base[0], p2[1])
        e.cotas.append(CotaTela(a, b, round(math.dist(p1, p2))))
    return e
