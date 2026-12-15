"""Decoração automática do render: só na foto, nunca no projeto nem nas plantas.

O render monta o cômodo como ele está no projeto; um cômodo sem cortina, tapete ou
quadro sai com cara de maquete vazia. Aqui entram peças "de arrumação", escolhidas pelo
tipo do cômodo e encaixadas no que já existe:

- **cortina** dos dois lados de cada janela (menos cozinha, banheiro, lavabo e área de serviço);
- **tapete** sob a cama (quarto) ou na frente do sofá (sala);
- **quadros** (dupla) na parede atrás da cabeceira ou do sofá;
- **planta** num canto livre (quarto, sala, escritório);
- **abajur** aceso em cada criado-mudo;
- **manta** no pé da cama (feita junto com a cama, em ``cena._Feitio.cama``).

Nada aqui é medida do projeto: as peças não contam como "estimadas", não entram nas
checagens e somem com ``decorar=False``. Peça que não cabe (atrás de um guarda-roupa,
fora do cômodo, em cima de outro móvel) simplesmente não entra.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

from shapely import LineString, Point, Polygon
from shapely.affinity import rotate, translate
from shapely.ops import unary_union

from interiores_core import geometria
from interiores_core.modelo import Janela, Movel

if TYPE_CHECKING:
    from interiores_render.cena import _Cena

CORES_DECORACAO = {
    "cortina": "#ECE7DE",
    "varao": "#3A3836",
    "tapete": "#D9D1C3",
    "tapete_borda": "#B9AE9C",
    "manta": "#8E8478",
    "moldura_quadro": "#24211F",
    "fundo_quadro": "#F1ECE3",
    "arte_1": "#C49A7A",
    "arte_2": "#7D8C82",
    "vaso": "#E6E1D8",
    "terra": "#3B2F26",
    "folha": "#4E6A43",
    "folha_escura": "#3C5434",
    "cupula": "#F3E9D8",
}

SEM_CORTINA = {"banheiro", "lavabo", "area_servico", "cozinha"}
COM_PLANTA = {"quarto", "sala", "escritorio"}
TIPOS_DECORACAO = ("cortina", "tapete", "quadro", "planta", "abajur")
"""Tipos de peça da decoração; um móvel do projeto com o mesmo tipo toma o lugar dela."""


def _ret(cx: float, cy: float, larg: float, prof: float, graus: float) -> Polygon:
    """Retângulo centrado em (cx, cy), girado em graus."""
    r = Polygon(
        [(-larg / 2, -prof / 2), (larg / 2, -prof / 2), (larg / 2, prof / 2), (-larg / 2, prof / 2)]
    )
    return translate(rotate(r, graus, origin=(0, 0)), cx, cy)


class Decorador:
    """Arruma o cômodo da ``cena`` (só peças da foto)."""

    def __init__(self, cena: _Cena) -> None:
        self.cena = cena
        self.tipo = cena.comodo.tipo
        presentes = {m.tipo for m in cena.moveis}
        self.faltam = [t for t in TIPOS_DECORACAO if t not in presentes]
        self.ocupado: list[Polygon] = []
        """Pegada no piso das peças postas aqui (a câmera não fica dentro da planta)."""

    # ------------------------------------------------------------ apoio

    def _mat(self, nome: str, **extra: Any) -> str:
        return self.cena.material(f"deco-{nome}", CORES_DECORACAO[nome], **extra)

    def _caixa(
        self,
        nome: str,
        centro: tuple[float, float, float],
        tamanho: tuple[float, float, float],
        graus: float,
        material: str,
        chanfro: float = 0.0,
    ) -> None:
        self.cena.caixa(
            self.cena._n(f"deco-{nome}"), centro, tamanho, graus, material, chanfro,
            extras={"decoracao": nome},
        )  # fmt: skip

    def _obstaculos(self, menos: Movel | None = None, altura_min: float = 700) -> Any:
        """Pegada dos móveis no piso com pelo menos ``altura_min`` (menos ``menos``)."""
        return unary_union(
            [
                geometria.poligono_movel(m)
                for m in self.cena.moveis
                if m.ocupa_piso and m is not menos and m.altura.valor >= altura_min
            ]
            + self.ocupado
        )

    def _parede_atras(self, m: Movel, alcance: float = 400) -> float | None:
        """Distância das costas do móvel até a parede atrás dele (``None`` se longe)."""
        d = m.profundidade.valor / 2
        costas = geometria.girar_movel(m, 0, -d)
        fundo = geometria.girar_movel(m, 0, -d - alcance)
        corte = LineString([costas, fundo]).intersection(self.cena.util.exterior)
        if corte.is_empty:
            return None
        return float(Point(costas).distance(corte))

    def _centro(self, ab: Any) -> Point:
        """Meio do vão de uma porta ou janela, no eixo da parede."""
        parede = self.cena.pav.parede(ab.parede)
        assert parede is not None
        u, _ = geometria.direcao(parede)
        t = ab.distancia_inicio.valor + ab.largura.valor / 2
        return Point(parede.inicio[0] + u[0] * t, parede.inicio[1] + u[1] * t)

    # ------------------------------------------------------------ peças

    def tudo(self) -> None:
        if "cortina" in self.faltam and self.tipo not in SEM_CORTINA:
            self.cortinas()
        if "tapete" in self.faltam:
            self.tapete()
        if "quadro" in self.faltam:
            self.quadros()
        if "abajur" in self.faltam:
            self.abajures()
        if "planta" in self.faltam and self.tipo in COM_PLANTA:
            self.planta()

    def cortinas(self) -> None:
        """Duas folhas franzidas, do varão quase no teto até o piso, ao lado da janela."""
        cena = self.cena
        pano = self._mat("cortina", rugosidade=0.95, textura="tecido")
        varao = self._mat("varao", rugosidade=0.35, metal=True)
        topo = cena.pe - 60
        obst = self._obstaculos()
        for ab in cena.pav.aberturas:
            parede = cena.pav.parede(ab.parede)
            if not isinstance(ab, Janela) or parede is None or ab.parede not in cena.comodo.paredes:
                continue
            u, n = geometria.direcao(parede)
            s = 1 if parede.lado_a == cena.comodo.id else -1
            nx, ny = n[0] * s, n[1] * s  # para dentro do cômodo
            face = parede.espessura.valor / 2
            graus = math.degrees(math.atan2(u[1], u[0]))
            d0 = ab.distancia_inicio.valor
            d1 = d0 + ab.largura.valor

            def ponto(
                t: float, k: float, p0: Any = parede.inicio, u: Any = u, n: Any = (nx, ny),
                face: float = face,
            ) -> tuple[float, float]:  # fmt: skip
                """``t`` ao longo da parede, ``k`` para dentro a partir da face."""
                return (p0[0] + u[0] * t + n[0] * (face + k), p0[1] + u[1] * t + n[1] * (face + k))

            postas = []
            for lado, (t0, t1) in (("e", (d0 - 260, d0 + 90)), ("d", (d1 - 90, d1 + 260))):
                cx, cy = ponto((t0 + t1) / 2, 125)
                pegada = _ret(cx, cy, t1 - t0, 110, graus)
                if not cena.util.buffer(1).contains(pegada) or pegada.intersects(obst):
                    continue
                postas.append((t0, t1))
                pregas = 6
                passo = (t1 - t0) / pregas
                for i in range(pregas):  # pregas: fundo e frente alternados
                    k0, k1 = (75, 160) if i % 2 else (95, 175)
                    px, py = ponto(t0 + passo * (i + 0.5), (k0 + k1) / 2)
                    self._caixa(
                        f"cortina-{ab.id}-{lado}{i}",
                        (px, py, (20 + topo) / 2),
                        (passo + 18, k1 - k0, topo - 20),
                        graus,
                        pano,
                        chanfro=30,
                    )
                self.ocupado.append(pegada)
            if postas:
                t0 = min(t for t, _ in postas) - 40
                t1 = max(t for _, t in postas) + 40
                vx, vy = ponto((t0 + t1) / 2, 125)
                self._caixa(f"varao-{ab.id}", (vx, vy, topo + 15), (t1 - t0, 22, 22), graus,
                            varao, chanfro=8)  # fmt: skip

    def _ancora(self) -> Movel | None:
        """Móvel que organiza o cômodo: a cama (quarto) ou o sofá (sala e outros)."""
        prefer = ("cama", "sofa") if self.tipo == "quarto" else ("sofa", "cama")
        for tipo in prefer:
            m = next((m for m in self.cena.moveis if m.tipo == tipo and m.ocupa_piso), None)
            if m is not None:
                return m
        return None

    def tapete(self) -> None:
        """Tapete com borda: sob os 2/3 do pé da cama, ou na frente do sofá."""
        m = self._ancora()
        if m is None:
            return
        w, d = m.largura.valor / 2, m.profundidade.valor / 2
        if m.tipo == "cama":
            larg, y0 = 2 * w + 1100, -d + 2 * d * 0.35
            prof = min(2 * d * 0.65 + 600, 2300)
        else:  # sofá: os pés da frente em cima do tapete
            larg, y0 = 2 * w + 200, d - 250
            prof = 1800.0
        obst = self._obstaculos(menos=m)
        livre = self.cena.util.buffer(-60)
        for fator in (1.0, 0.85, 0.7, 0.55):
            lg, pf = larg * fator, prof * fator
            if m.tipo == "cama":
                lg = max(lg, 2 * w + 300)
            cx, cy = geometria.girar_movel(m, 0, y0 + pf / 2)
            pegada = _ret(cx, cy, lg, pf, m.rotacao)
            if livre.contains(pegada) and not pegada.intersects(obst):
                break
        else:
            return
        borda = self._mat("tapete_borda", rugosidade=1.0, textura="tecido")
        miolo = self._mat("tapete", rugosidade=1.0, textura="tecido")
        self._caixa("tapete", (cx, cy, 6), (lg, pf, 12), m.rotacao, borda, chanfro=4)
        self._caixa("tapete-miolo", (cx, cy, 7), (lg - 160, pf - 160, 13), m.rotacao, miolo)

    def quadros(self) -> None:
        """Dupla de quadros na parede atrás da cabeceira (ou do sofá), centrada no móvel."""
        m = self._ancora()
        if m is None:
            return
        folga = self._parede_atras(m)
        if folga is None:
            return
        w, d = m.largura.valor / 2, m.profundidade.valor / 2
        larg_q = min(520.0, (2 * w * 0.62 - 80) / 2)
        alt_q = larg_q * 1.3
        if m.tipo == "cama":  # acima da cabeceira (ver ``_Feitio.cama``)
            base = max(m.altura.valor + 450, 1000.0) + 220
        else:
            base = max(m.altura.valor + 250, 1100.0)
        if base + alt_q > self.cena.pe - 150:
            return
        moldura = self._mat("moldura_quadro", rugosidade=0.5)
        fundo = self._mat("fundo_quadro", rugosidade=0.9)
        artes = (self._mat("arte_1", rugosidade=0.9), self._mat("arte_2", rugosidade=0.9))
        y_parede = -d - folga  # face da parede, no referencial do móvel
        zc = base + alt_q / 2
        for i, sinal in enumerate((-1, 1)):
            x = sinal * (larg_q / 2 + 40)

            def em(dx: float, dy: float, x: float = x) -> tuple[float, float]:
                return geometria.girar_movel(m, x + dx, y_parede + dy)

            cx, cy = em(0, 15)
            self._caixa(f"quadro{i}", (cx, cy, zc), (larg_q, 30, alt_q), m.rotacao, moldura, 3)
            fx, fy = em(0, 31)
            self._caixa(f"quadro{i}-fundo", (fx, fy, zc), (larg_q - 40, 2, alt_q - 40),
                        m.rotacao, fundo)  # fmt: skip
            # arte: um bloco de cor na metade de baixo (abstrato, discreto)
            ax, ay = em(0, 32.5)
            self._caixa(f"quadro{i}-arte", (ax, ay, zc - alt_q * 0.12),
                        (larg_q - 160, 2, alt_q * 0.45), m.rotacao, artes[i])  # fmt: skip

    def abajures(self) -> None:
        """Abajur aceso em cima de cada criado-mudo."""
        cupula = self.cena.material(
            "deco-cupula", CORES_DECORACAO["cupula"], rugosidade=0.9, emissao=2.5
        )
        metal = self._mat("varao", rugosidade=0.35, metal=True)
        for m in self.cena.moveis:
            if m.tipo != "criado_mudo":
                continue
            topo = (m.elevacao.valor if m.elevacao else 0) + m.altura.valor
            cx, cy = geometria.girar_movel(m, 0, -m.profundidade.valor * 0.1)
            self._caixa(f"abajur-{m.id}-base", (cx, cy, topo + 15), (130, 130, 30), m.rotacao,
                        metal, 10)  # fmt: skip
            self._caixa(f"abajur-{m.id}-haste", (cx, cy, topo + 160), (18, 18, 260), m.rotacao,
                        metal)  # fmt: skip
            self._caixa(f"abajur-{m.id}-cupula", (cx, cy, topo + 330), (260, 260, 210),
                        m.rotacao, cupula, 60)  # fmt: skip

    def planta(self) -> None:
        """Espada-de-são-jorge num vaso, no canto livre mais longe das portas."""
        cena = self.cena
        livre = cena._livre(230)
        portas = [self._centro(ab) for ab in cena.pav.aberturas if ab.parede in cena.comodo.paredes]
        anel = list(cena.util.exterior.coords)[:-1]
        c = cena.util.centroid
        candidatos = []
        for x, y in anel:
            dx, dy = c.x - x, c.y - y
            dist = math.hypot(dx, dy) or 1.0
            for recuo in (330, 450, 600):
                p = Point(x + dx / dist * recuo, y + dy / dist * recuo)
                if livre.contains(p) and not any(p.distance(o) < 200 for o in self.ocupado):
                    longe = min((p.distance(q) for q in portas), default=1e9)
                    candidatos.append((longe, p))
                    break
        if not candidatos:
            return
        _, p = max(candidatos, key=lambda t: t[0])
        vaso = self._mat("vaso", rugosidade=0.5)
        terra = self._mat("terra", rugosidade=1.0)
        folhas = (self._mat("folha", rugosidade=0.6), self._mat("folha_escura", rugosidade=0.6))
        self._caixa("planta-vaso", (p.x, p.y, 190), (320, 320, 380), 0.0, vaso, 25)
        self._caixa("planta-terra", (p.x, p.y, 375), (280, 280, 20), 0.0, terra)
        # folhas: lâminas que saem da terra, sobem e se curvam para fora (malha)
        for i in range(18):
            ang = math.radians(i * 137.5)  # ângulo de ouro: espalha sem padrão
            comprimento = 650 + (i * 97) % 420
            abertura = 0.25 + ((i * 53) % 100) / 100 * 0.55  # quanto a folha deita
            vertices, faces = _folha(p.x, p.y, 385.0, ang, comprimento, 85.0, abertura)
            self.cena.malha(self.cena._n(f"deco-planta-folha{i}"), vertices, faces,
                            folhas[i % 2])  # fmt: skip
        self.ocupado.append(Point(p.x, p.y).buffer(200))


def _folha(
    x: float, y: float, z: float, ang: float, comprimento: float, largura: float,
    abertura: float, segmentos: int = 6,
) -> tuple[list[tuple[float, float, float]], list[list[int]]]:  # fmt: skip
    """Folha comprida (lanceolada) partindo de (x, y, z), na direção ``ang`` (rad).

    Sobe e se curva para fora: o quanto ela deita cresce com o comprimento (``abertura``,
    0 = em pé); a largura afina na ponta. Dois vértices por segmento (bordas da folha).
    """
    dx, dy = math.cos(ang), math.sin(ang)
    lx, ly = -dy, dx  # de lado (largura da folha)
    vertices: list[tuple[float, float, float]] = []
    for k in range(segmentos + 1):
        t = k / segmentos
        fora = comprimento * abertura * t * t  # curva: deita mais perto da ponta
        alto = comprimento * (1 - abertura * 0.6) * math.sin(t * math.pi / 2)
        meia = largura / 2 * math.sin(math.pi * min(0.15 + t * 0.85, 1.0)) + 4
        cx, cy, cz = x + dx * fora, y + dy * fora, z + alto
        vertices += [(cx + lx * meia, cy + ly * meia, cz), (cx - lx * meia, cy - ly * meia, cz)]
    faces = [[2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2] for k in range(segmentos)]
    return vertices, faces


def decorar(cena: _Cena) -> list[Polygon]:
    """Põe a decoração na ``cena``; devolve a pegada no piso do que entrou."""
    d = Decorador(cena)
    d.tudo()
    return d.ocupado
