"""Enfeites em 3D: louça, talheres, livros, vasos e peças de parede.

O que é redondo sai de um **torno** (:func:`tornear`): um perfil raio × altura girado em volta
de um eixo, como numa olaria. O resto são caixas, como nos outros móveis.
"""

from __future__ import annotations

import itertools
import math
from dataclasses import replace
from typing import TYPE_CHECKING

from interiores_core import enfeites

if TYPE_CHECKING:
    from interiores_render.cena import _Feitio

Vetor3 = tuple[float, float, float]
Perfil = list[tuple[float, float]]
Malha = tuple[list[Vetor3], list[list[int]]]

LADOS = 28
AUREO = 2.399963  # ângulo áureo (rad): espalha folhas e flores sem repetir
CIMA: Vetor3 = (0.0, 0.0, 1.0)
FRENTE: Vetor3 = (0.0, 1.0, 0.0)
LIVROS = ("#2F4858", "#C9B79C", "#8A3B2E", "#E8E2D6", "#55624A", "#B98B4E")


def _base_do_eixo(eixo: Vetor3) -> tuple[Vetor3, Vetor3, Vetor3]:
    """Dois vetores que fecham com ``eixo`` um sistema destro (a × b = eixo)."""
    n = math.sqrt(sum(v * v for v in eixo))
    ex, ey, ez = (v / n for v in eixo)
    rx, ry, rz = (0.0, 0.0, 1.0) if abs(ez) < 0.9 else (0.0, 1.0, 0.0)
    ax, ay, az = ry * ez - rz * ey, rz * ex - rx * ez, rx * ey - ry * ex
    n = math.sqrt(ax * ax + ay * ay + az * az)
    ax, ay, az = ax / n, ay / n, az / n
    b = (ey * az - ez * ay, ez * ax - ex * az, ex * ay - ey * ax)
    return (ax, ay, az), b, (ex, ey, ez)


def tornear(origem: Vetor3, perfil: Perfil, eixo: Vetor3 = CIMA, lados: int = LADOS) -> Malha:
    """Gira ``perfil`` (raio, altura) em volta de ``eixo``. O perfil sobe por fora (e desce
    por dentro, na peça oca); raio 0 fecha a ponta. Faces vistas de fora."""
    a, b, e = _base_do_eixo(eixo)
    verts: list[Vetor3] = []
    aneis: list[list[int]] = []
    for raio, alt in perfil:
        anel = []
        for k in range(lados if raio > 0.01 else 1):
            t = 2 * math.pi * k / lados
            c, s = raio * math.cos(t), raio * math.sin(t)
            verts.append(
                (
                    origem[0] + a[0] * c + b[0] * s + e[0] * alt,
                    origem[1] + a[1] * c + b[1] * s + e[1] * alt,
                    origem[2] + a[2] * c + b[2] * s + e[2] * alt,
                )
            )
            anel.append(len(verts) - 1)
        aneis.append(anel)
    faces: list[list[int]] = []
    for de, para in itertools.pairwise(aneis):
        for k in range(lados):
            j = (k + 1) % lados
            if len(de) > 1 and len(para) > 1:
                faces.append([de[k], de[j], para[j], para[k]])
            elif len(para) > 1:
                faces.append([de[0], para[j], para[k]])
            elif len(de) > 1:
                faces.append([de[k], de[j], para[0]])
    return verts, faces


def folha(pe: Vetor3, rumo: float, comp: float, larg: float, subida: float) -> Malha:
    """Folha curva: sobe ``subida`` e cai na ponta. Duas faces (frente e verso)."""
    c, s = math.cos(rumo), math.sin(rumo)
    meia = [(0.0, 0.12), (0.3, 0.85), (0.6, 1.0), (0.85, 0.55), (1.0, 0.04)]
    linha = []
    for t, k in meia:
        r, z = comp * t, subida * math.sin(math.pi * min(1.0, 0.75 * t))
        linha.append((r, z, larg / 2 * k))
    verts: list[Vetor3] = []
    for dz in (1.2, 0.0):  # frente e verso separados: cada lado recebe a sua luz
        for r, z, m in linha:
            for lado in (-1, 1):
                verts.append(
                    (pe[0] + c * r - s * m * lado, pe[1] + s * r + c * m * lado, pe[2] + z + dz)
                )
    n = 2 * len(linha)
    faces = []
    for i in range(0, n - 2, 2):
        faces.append([i, i + 2, i + 3, i + 1])
        faces.append([n + i + 1, n + i + 3, n + i + 2, n + i])
    return verts, faces


def _esfera(r: float, partes: int = 8) -> Perfil:
    """Perfil de uma esfera apoiada em 0."""
    return [
        (r * math.sin(math.pi * k / partes), r - r * math.cos(math.pi * k / partes))
        for k in range(partes + 1)
    ]


def _escala(perfil: Perfil, raio: float, altura: float) -> Perfil:
    return [(r * raio, z * altura) for r, z in perfil]


def curva(pontos: Perfil, passos: int = 5) -> Perfil:
    """Linha suave (Catmull-Rom) que passa por todos os ``pontos``."""
    p = [pontos[0], *pontos, pontos[-1]]
    saida = [pontos[0]]
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:], strict=False):
        for k in range(1, passos + 1):
            t = k / passos
            x, y = (
                0.5 * (2 * b[i] + (c[i] - a[i]) * t + (2 * a[i] - 5 * b[i] + 4 * c[i] - d[i]) * t**2
                       + (3 * b[i] - a[i] - 3 * c[i] + d[i]) * t**3)
                for i in (0, 1)
            )  # fmt: skip
            saida.append((max(0.0, x), y))
    return saida


def _virar(f: _Feitio) -> None:
    """Meia-volta no conjunto: foi montado para quem senta em -y, mas o lado de uso do móvel
    que o segura é a frente (+y)."""
    viradas = []
    for p in f.pecas:
        x0, y0, z0, x1, y1, z1 = p.caixa
        malha = p.malha and ([(-x, -y, z) for x, y, z in p.malha[0]], p.malha[1])
        viradas.append(replace(p, caixa=(-x1, -y1, z0, -x0, -y0, z1), malha=malha or None))
    f.pecas[:] = viradas


# ---------------------------------------------------------------- peças


def montar(f: _Feitio) -> None:
    """Monta o enfeite ``f.m`` (tipo e modelo do catálogo)."""
    PECAS[f.m.tipo](f)


def _vidro(f: _Feitio) -> str:
    return f.cena.material("cristal", "#EAF3F5", rugosidade=0.02, vidro=True)


def _aco(f: _Feitio) -> str:
    return f.cena.material("talher", "#C9CCD0", rugosidade=0.22, metal=True)


def _taca(f: _Feitio, cx: float, cy: float, r: float, h: float, modelo: str, nome: str) -> None:
    z = f.base
    if modelo == "copo":
        perfil = [(0, 0), (0.86, 0), (1, 1), (0.95, 1), (0.8, 0.08), (0, 0.08)]
    else:
        fina = modelo == "espumante"
        bojo = [(0.62, 0.5), (0.95, 0.64), (1.0, 0.75), (0.8, 1.0)]
        if fina:
            bojo = [(0.5, 0.5), (0.78, 0.66), (0.8, 0.8), (0.68, 1.0)]
        bojo = curva([(0.14, 0.42), *bojo])[1:]
        dentro = [(a - 0.04, b) for a, b in reversed(bojo) if a > 0.3]
        pe = 0.95 if fina else 0.82
        perfil = [(0, 0), (pe, 0), (pe, 0.008), (0.12, 0.03), (0.07, 0.08), (0.07, 0.38),
                  (0.14, 0.42), *bojo, *dentro, (0, 0.46)]  # fmt: skip
    f.torno(nome, (cx, cy, z), _escala(perfil, r, h), _vidro(f))


def taca(f: _Feitio) -> None:
    for i, (cx, r) in enumerate(enfeites.repeticoes(f.m)):
        _taca(f, cx, 0.0, r, f.h, f.m.modelo or "", f"taca{i}")


def _perfil_prato(r: float, h: float) -> Perfil:
    return _escala(
        [(0, 0), (0.58, 0), (0.64, 0.25), (1, 0.85), (1, 1), (0.66, 0.5), (0.58, 0.28), (0, 0.28)],
        r, h,
    )  # fmt: skip


def prato(f: _Feitio) -> None:
    r = min(f.w, f.d)
    if f.m.modelo == "tigela":
        fora = [(0, 0), (0.42, 0), (0.45, 0.07), (0.75, 0.3), (0.95, 0.7), (1, 1)]
        dentro = [(0.96, 1), (0.9, 0.7), (0.7, 0.34), (0.4, 0.13), (0, 0.12)]
        f.torno("tigela", (0, 0, f.base), _escala([*fora, *dentro], r, f.h))
        return
    if f.m.modelo == "pilha":
        n = 6
        alto = min(24.0, f.h * 0.4)
        for i in range(n):
            z = f.base + i * (f.h - alto) / (n - 1)
            f.torno(f"prato{i}", (0, 0, z), _perfil_prato(r, alto))
        return
    baixo = f.h * 0.65
    f.torno("prato0", (0, 0, f.base), _perfil_prato(r, baixo))
    clara = f.cena.material("louca-clara", "#FBFAF6", rugosidade=0.25)
    f.torno("prato1", (0, 0, f.base + baixo * 0.4), _perfil_prato(r * 0.72, f.h - baixo * 0.4),
            clara)  # fmt: skip


def _talher(f: _Feitio, qual: str, cx: float, y0: float, comp: float, nome: str) -> None:
    """Talher deitado, cabo para quem come (-y) e ponta para +y."""
    z, e, aco = f.base, min(3.0, f.h), _aco(f)
    cabo = comp * 0.6
    f.p(f"{nome}-cabo", cx - 5, y0, z, cx + 5, y0 + cabo, z + e, aco, 1.5)
    y1 = y0 + cabo
    if qual == "faca":
        f.p(f"{nome}-lamina", cx - 8, y1, z, cx + 8, y0 + comp, z + e * 0.6, aco, 1)
    elif qual == "garfo":
        meio = y0 + comp * 0.76
        f.p(f"{nome}-pescoco", cx - 3, y1, z, cx + 3, meio, z + e, aco)
        f.p(f"{nome}-palma", cx - 11, meio, z, cx + 11, meio + comp * 0.06, z + e, aco, 1)
        for k in range(4):
            x = cx - 11 + k * 6.2
            f.p(f"{nome}-dente{k}", x, meio + comp * 0.06, z, x + 3.4, y0 + comp, z + e, aco)
    else:
        raio = comp * 0.09
        f.p(f"{nome}-pescoco", cx - 3, y1, z, cx + 3, y0 + comp - 2 * raio, z + e, aco)
        f.torno(f"{nome}-concha", (cx, y0 + comp - raio, z),
                [(0, 0), (raio * 0.7, 0.5), (raio, e), (raio * 0.9, e), (0, 1.2)], aco)  # fmt: skip


def talheres(f: _Feitio) -> None:
    if f.m.modelo == "porta_talheres":
        r, copo = min(f.w, f.d), f.h * 0.55
        f.torno("pote", (0, 0, f.base), [(0, 0), (r * 0.94, 0), (r, copo), (r * 0.93, copo),
                                         (r * 0.88, 5), (0, 5)])  # fmt: skip
        aco = _aco(f)
        for i in range(7):
            a = i * AUREO
            x, y, tomba = math.cos(a), math.sin(a), 0.16
            alto = f.h * (0.8 + 0.03 * (i % 4))
            eixo = (x * tomba, y * tomba, 1.0)
            pe = (x * r * 0.25, y * r * 0.25, f.base + 6)
            ponta = 11.0 if i % 2 else 7.0
            cabo = [(0, 0), (3.5, 0), (3, alto * 0.7), (ponta, alto * 0.86)]
            cabo += [(ponta * 0.8, alto * 0.95), (0, alto)]
            f.torno(f"cabo{i}", pe, cabo, aco, eixo, 10)
        return
    comp = 2 * f.d
    for i, (qual, k) in enumerate((("garfo", -0.7), ("faca", 0.0), ("colher", 0.7))):
        _talher(f, qual, k * f.w, -f.d, comp * (0.94 if i == 2 else 1.0), f"{qual}{i}")
    _virar(f)


def lugar_posto(f: _Feitio) -> None:
    """Visto de quem senta em -y: garfo à esquerda, faca e colher à direita, taça no alto."""
    w, d = f.w, f.d
    pano = f.cena.material("jogo-americano", "#B9AC97", rugosidade=0.95, textura="tecido")
    f.p("jogo", -w, -d, f.base, w, d, f.base + 2, pano)
    r = min(w * 0.56, d * 0.8)
    cx, cy = -w * 0.08, -d + r + 12
    f.torno("prato0", (cx, cy, f.base + 2), _perfil_prato(r, 24))
    clara = f.cena.material("louca-clara", "#FBFAF6", rugosidade=0.25)
    f.torno("prato1", (cx, cy, f.base + 11), _perfil_prato(r * 0.72, 20), clara)
    base, altura = f.base, f.h
    f.base, f.h = base + 2, 5.0
    _talher(f, "garfo", cx - r - 18, cy - 95, 190, "garfo")
    _talher(f, "faca", cx + r + 18, cy - 95, 195, "faca")
    _talher(f, "colher", cx + r + 44, cy - 95, 180, "colher")
    f.h = altura - 2
    rt = min(40.0, d * 0.25)
    _taca(f, w - rt - 4, d - rt - 4, rt, f.h, "vinho", "taca")
    f.base, f.h = base, altura
    _virar(f)


def _livro_cor(f: _Feitio, i: int) -> str:
    """Um livro em cada seis leva a cor escolhida para a peça; os outros variam."""
    k = i % len(LIVROS)
    return f.mat if k == 0 else f.cena.material(f"livro-{k}", LIVROS[k], rugosidade=0.7)


def livros(f: _Feitio) -> None:
    papel = f.cena.material("papel-livro", "#F3EEDF", rugosidade=0.95)
    w, d, z0 = f.w, f.d, f.base
    if f.m.modelo == "pilha":
        n = max(2, round(f.h / 32))
        e = f.h / n
        for i in range(n):
            k, z, cor = (0.0, 14.0, 5.0, 22.0)[i % 4], z0 + i * e, _livro_cor(f, i)
            x0, x1, y0, y1 = -w + k, w - k * 0.6, -d + k * 0.5, d - k * 0.7
            f.p(f"capa{i}a", x0, y0, z, x1, y1, z + 3, cor)
            f.p(f"capa{i}b", x0, y0, z + e - 3.5, x1, y1, z + e - 0.5, cor)
            f.p(f"lombada{i}", x0, y1 - 3, z + 3, x1, y1, z + e - 3.5, cor)
            f.p(f"miolo{i}", x0 + 4, y0 + 4, z + 3, x1 - 4, y1 - 3, z + e - 3.5, papel)
        return
    for i, (x0, x1) in enumerate(enfeites.livros(f.m)):
        alto = f.h * (1.0, 0.88, 0.95, 0.8, 0.92, 0.85)[i % 6]
        fundo = d - (0.0, 10.0, 4.0, 14.0)[i % 4]
        cor = _livro_cor(f, i)
        x0, x1 = x0 + 0.6, x1 - 0.6
        f.p(f"lombada{i}", x0, fundo - 4, z0, x1, fundo, z0 + alto, cor, 1.5)
        f.p(f"capa{i}a", x0, -d, z0, x0 + 2.5, fundo - 4, z0 + alto, cor)
        f.p(f"capa{i}b", x1 - 2.5, -d, z0, x1, fundo - 4, z0 + alto, cor)
        f.p(f"miolo{i}", x0 + 2.5, -d + 4, z0 + 3, x1 - 2.5, fundo - 4, z0 + alto - 4, papel)


BOJUDO = [(0, 0), (0.52, 0),
          *curva([(0.58, 0.02), (0.9, 0.25), (1, 0.45), (0.88, 0.66), (0.5, 0.84), (0.44, 0.9),
                  (0.55, 1)]),
          *curva([(0.47, 1), (0.36, 0.9), (0.4, 0.82)]), (0, 0.75)]  # fmt: skip
GARRAFA = [(0, 0), (0.8, 0),
           *curva([(0.9, 0.02), (1, 0.12), (0.98, 0.3), (0.72, 0.5), (0.34, 0.66), (0.26, 0.8),
                   (0.36, 1)]),
           *curva([(0.28, 1), (0.18, 0.8)]), (0, 0.75)]  # fmt: skip
CACHEPO = [(0, 0), (0.72, 0), (0.78, 0.03), (1, 1), (0.9, 1), (0.86, 0.88), (0, 0.88)]


def vaso(f: _Feitio) -> None:
    r, h, o = min(f.w, f.d), f.h, (0.0, 0.0, f.base)
    modelo = f.m.modelo or "classico"
    if modelo in ("classico", "garrafa", "piso"):
        f.torno("vaso", o, _escala(GARRAFA if modelo == "garrafa" else BOJUDO, r, h))
        return
    verde = f.cena.material("folhagem", "#4E6A43", rugosidade=0.7)
    escuro = f.cena.material("folhagem-escura", "#3C5434", rugosidade=0.7)
    if modelo == "flores":
        pote = h * 0.5
        f.torno("vaso", o, _escala(BOJUDO, r * 0.6, pote))
        petalas = f.cena.material("petala", "#E9C7C0", rugosidade=0.8)
        branca = f.cena.material("petala-clara", "#F6EFE3", rugosidade=0.8)
        for i in range(11):
            a, abre = i * AUREO, math.sqrt((i + 0.5) / 11)
            raio = r * 0.17
            alcance = (r - raio) * abre
            z = f.base + h - 2 * raio - (h * 0.26) * abre**2
            pe = (0.0, 0.0, f.base + pote * 0.85)
            rumo = (math.cos(a) * alcance, math.sin(a) * alcance, z - pe[2])
            comp = math.sqrt(sum(v * v for v in rumo))
            f.torno(f"haste{i}", pe, [(0, 0), (2, 0), (2, comp), (0, comp)], verde, rumo, 6)
            f.torno(f"flor{i}", (rumo[0], rumo[1], z), _esfera(raio, 6),
                    petalas if i % 3 else branca, lados=12)  # fmt: skip
            if i % 2:
                f.malha(f"folha{i}", folha(pe, a + 0.6, r * 0.75, r * 0.2, h * 0.16), escuro)
        return
    pote = h * 0.4
    f.torno("vaso", o, _escala(CACHEPO, r * 0.55, pote))
    terra = f.cena.material("terra-vaso", "#3B2F26", rugosidade=1.0)
    f.torno("terra", (0, 0, f.base + pote * 0.88), [(r * 0.48, 0), (r * 0.46, 3), (0, 4)], terra)
    for i in range(16):
        alto = 1 - i / 22
        pe = (0.0, 0.0, f.base + pote * 0.9)
        comp, subida = r * (0.62 + 0.36 * (i / 15)), (h - pote) * 0.97 * alto
        f.malha(
            f"folha{i}", folha(pe, i * AUREO, comp, r * 0.3, subida), verde if i % 2 else escuro
        )


def escultura(f: _Feitio) -> None:
    if f.m.modelo == "esferas":
        raios = (1.0, 0.72, 0.5)
        k = min(f.d, f.h / 2, 2 * f.w / (2 * sum(raios)))
        x = -k * sum(raios)
        for i, p in enumerate(raios):
            f.torno(f"esfera{i}", (x + k * p, 0, f.base), _esfera(k * p, 12))
            x += 2 * k * p
        return
    pe = min(24.0, f.h * 0.12)
    f.p("base", -f.w * 0.5, -f.d, f.base, f.w * 0.5, f.d, f.base + pe, f.metal_preto, 2)
    fora = min(f.w, (f.h - pe) / 2)
    tubo = fora * 0.17
    centro = (0.0, 0.0, f.base + pe + fora)
    anel = [
        (fora - tubo + tubo * math.cos(t), tubo * math.sin(t))
        for t in (2 * math.pi * k / 14 for k in range(15))
    ]
    f.torno("argola", centro, anel, None, FRENTE, 40)


def vela(f: _Feitio) -> None:
    pavio = f.cena.material("pavio", "#2A2522", rugosidade=0.9)
    for i, (cx, r) in enumerate(enfeites.repeticoes(f.m)):
        alto = (f.h - 12) * (1.0, 0.72, 0.5)[i % 3]
        corpo = [(0, 0), (r, 0), (r, alto - 3), (r - 3, alto), (r * 0.6, alto - 2), (0, alto - 4)]
        f.torno(f"vela{i}", (cx, 0, f.base), corpo)
        f.p(f"pavio{i}", cx - 1, -1, f.base + alto - 4, cx + 1, 1, f.base + alto + 10, pavio)


def _moldura(f: _Feitio, e: float, miolo: str) -> None:
    """Quatro réguas e o miolo recuado."""
    w, d, b, t = f.w, f.d, f.base, f.topo
    f.p("moldura-e", -w, -d, b, -w + e, d, t, chanfro=1.5)
    f.p("moldura-d", w - e, -d, b, w, d, t, chanfro=1.5)
    f.p("moldura-b", -w + e, -d, b, w - e, d, b + e, chanfro=1.5)
    f.p("moldura-t", -w + e, -d, t - e, w - e, d, t, chanfro=1.5)
    f.p("miolo", -w + e, -d, b + e, w - e, d * 0.4, t - e, miolo)


def quadro(f: _Feitio) -> None:
    """Arte abstrata: sol, faixas de terra e um arco, sobre papel claro."""
    papel = f.cena.material("papel", "#FBFAF7", rugosidade=0.9)
    e = 22.0
    _moldura(f, e, papel)
    y = f.d * 0.4
    w, alt = f.w - e, f.h - 2 * e
    m = min(w, alt / 2) * 0.22  # passe-partout
    x0, x1, z0, z1 = -w + m, w - m, f.base + e + m, f.topo - e - m
    cores = ("#E7D9C4", "#C2703D", "#7D8C82", "#2F4858", "#D9A441")
    tons = [f.cena.material(f"arte-{i}", c, rugosidade=0.9) for i, c in enumerate(cores)]
    f.p("fundo-arte", x0, y, z0, x1, y + 0.6, z1, tons[0])
    h = z1 - z0
    f.p("faixa0", x0, y + 0.6, z0, x1, y + 1.2, z0 + h * 0.16, tons[3])
    f.p("faixa1", x0, y + 0.6, z0 + h * 0.16, x1, y + 1.2, z0 + h * 0.3, tons[2])
    f.p("faixa2", x0, y + 0.6, z0 + h * 0.3, x1, y + 1.2, z0 + h * 0.36, tons[1])
    r = min(x1 - x0, h) * 0.2
    f.torno("sol", ((x0 + x1) / 2 - r * 0.5, y + 0.6, z0 + h * 0.68), [(r, 0), (r, 0.8), (0, 0.8)],
            tons[4], FRENTE, 40)  # fmt: skip


def porta_retrato(f: _Feitio) -> None:
    foto = f.cena.material("foto-fundo", "#CFD8DA", rugosidade=0.4)
    d, frente = f.d, min(16.0, f.d)
    f.d = frente / 2
    _moldura(f, 14.0, foto)
    f.d = d
    y = frente / 2 * 0.4
    pele = f.cena.material("foto-pessoa", "#8A6A55", rugosidade=0.6)
    roupa = f.cena.material("foto-roupa", "#4C6272", rugosidade=0.6)
    r = min(f.w, f.h / 2) * 0.24
    for i, x in enumerate((-r * 1.05, r * 1.05)):
        z = f.base + f.h * 0.52 + i * 8
        f.p(f"corpo{i}", x - r * 1.05, y, f.base + 14, x + r * 1.05, y + 0.5, z - r * 0.8, roupa)
        f.torno(f"rosto{i}", (x, y, z), [(r, 0), (r, 0.8), (0, 0.8)], pele, FRENTE, 24)
    f.p("apoio", -12, -d, f.base, 12, -frente / 2, f.base + f.h * 0.55)


def espelho(f: _Feitio) -> None:
    prata = f.cena.material("espelho-decorativo", "#E9EDEF", rugosidade=0.03, metal=True)
    if not (f.m.modelo or "").startswith("redondo"):
        _moldura(f, 14.0, prata)
        return
    r, centro = min(f.w, f.h / 2), (0.0, -f.d, f.base + f.h / 2)
    e = 2 * f.d
    f.torno("moldura", centro, [(0, 0), (r, 0), (r, e), (r - 14, e), (r - 14, e * 0.5)],
            None, FRENTE, 56)  # fmt: skip
    f.torno("vidro", centro, [(r - 14, e * 0.5), (0, e * 0.5)], prata, FRENTE, 56)


def relogio(f: _Feitio) -> None:
    r, e = min(f.w, f.h / 2), 2 * f.d
    z = f.base + f.h / 2
    branco = f.cena.material("mostrador", "#F8F6F1", rugosidade=0.6)
    f.torno("aro", (0, -f.d, z), [(0, 0), (r, 0), (r, e), (r - 12, e), (r - 14, e * 0.6)],
            None, FRENTE, 48)  # fmt: skip
    f.torno("face", (0, -f.d, z), [(r - 14, e * 0.6), (0, e * 0.6)], branco, FRENTE, 48)
    y = -f.d + e * 0.6
    preto = f.metal_preto
    for k in range(12):
        a = math.pi * k / 6
        cx, cz, m = math.sin(a) * r * 0.78, z + math.cos(a) * r * 0.78, 5.0 if k % 3 == 0 else 2.5
        f.p(f"marca{k}", cx - m, y, cz - m, cx + m, y + 1, cz + m, preto)
    # 10 h 10: os ponteiros saem do centro, cada um no seu rumo
    for nome, a, comp, grossura in (("horas", -0.96, 0.45, 4.0), ("minutos", 1.05, 0.68, 2.5)):
        f.torno(nome, (0, y + 3, z), [(0, 0), (grossura, 0), (grossura * 0.6, r * comp),
                                      (0, r * comp)], preto,
                (-math.sin(a), 0.0, math.cos(a)), 8)  # fmt: skip


def prato_parede(f: _Feitio) -> None:
    tons = [None, *(f.cena.material(f"prato-arte{i}", c, rugosidade=0.3)
                    for i, c in enumerate(("#E9E2D3", "#7D8C82")))]  # fmt: skip
    for i, (cx, r) in enumerate(enfeites.repeticoes(f.m)):
        raio = min(r, f.h / 2) * (1.0, 0.8, 0.9)[i % 3]
        z = f.base + f.h / 2 + (0.0, f.h * 0.1, -f.h * 0.05)[i % 3]
        f.torno(f"prato{i}", (cx, -f.d, z), _perfil_prato(raio, 2 * f.d), tons[i % 3], FRENTE, 40)


def prateleira(f: _Feitio) -> None:
    f.p("tabua", -f.w, -f.d, f.base, f.w, f.d, f.topo, chanfro=2)


PECAS = {
    "taca": taca,
    "prato": prato,
    "talheres": talheres,
    "lugar_posto": lugar_posto,
    "livros": livros,
    "vaso_decorativo": vaso,
    "escultura": escultura,
    "vela": vela,
    "porta_retrato": porta_retrato,
    "quadro": quadro,
    "espelho": espelho,
    "relogio_parede": relogio,
    "prato_parede": prato_parede,
    "prateleira_parede": prateleira,
}
