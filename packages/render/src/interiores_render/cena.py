"""Monta a ``cena.json`` do cômodo: geometria pronta, materiais, câmeras e luzes.

Roda no Python do projeto (importa só ``interiores_core`` e stdlib). O script do
Blender (``bpy_cena.py``) só lê este JSON e constrói a cena (CLAUDE.md §2.4).

Unidade: mm (o script converte para metros). Coordenadas do pavimento, z para
cima a partir do piso do cômodo.

Elementos:

- ``prismas``: polígono na planta extrudado de ``z0`` a ``z1`` (paredes com os
  vãos recortados, piso, teto, rodapé, vidros);
- ``caixas``: paralelepípedo com centro, tamanho e rotação em z (peças dos móveis
  e folhas de porta);
- ``oculto_em``: câmeras em que o elemento não aparece (o teto, na vista de cima).
"""

from __future__ import annotations

import math
from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass, field, replace
from itertools import pairwise
from typing import Any

from shapely import LineString, Point, Polygon
from shapely import box as shapely_box
from shapely.geometry.base import BaseGeometry
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

from interiores_core import (
    aparelhos,
    bancada,
    catalogo,
    churrasqueira,
    cozinha_planejada,
    envidracamento,
    escadas,
    geometria,
    lavanderia,
    planejado,
    revestimentos,
    sala_planejada,
)
from interiores_core.acabamentos import ACABAMENTOS, cor_da_pedra
from interiores_core.carregar import ProjetoCarregado
from interiores_core.catalogo import Simbolo
from interiores_core.modelo import (
    Comodo,
    Envidracamento,
    Escada,
    Forro,
    Janela,
    Laje,
    Movel,
    Pavimento,
    Pilar,
    PontoInstalacao,
    Porta,
    Revestimento,
    Variacao,
)
from interiores_core.partes import ALTURA_MIN_CAIXA, CORPO, eh_cooktop, eh_cuba, parte_da_peca
from interiores_render import arredores, decoracao, enfeites3d
from interiores_render.interacao import (
    Acao,
    Movimento,
    Tipo,
    Vetor,
    corre,
    dobradica,
    tomba,
)

VERSAO_CENA = 38
GUARDA_CORPO = 40
"""Largura do corrimão do guarda-corpo (mm)."""
CORRIMAO = 50
"""Altura do corrimão (mm), em cima do vidro."""
AVISO_OBRA = "PRELIMINAR — NÃO USAR PARA OBRA"

CORES_PADRAO = {
    "parede": "#EEEAE3",
    "piso": "#B0906F",
    "teto": "#FAFAFA",
    "rodape": "#FFFFFF",
    "vidro": "#CFE6F2",
    "porta": "#F1EEE8",
    "colchao": "#F4F4F2",
    "travesseiro": "#FFFFFF",
    "tela": "#0E1116",
    "moldura": "#111111",
    "edredom": "#C8B9A6",
    "sombra": "#2B2622",
    "metal": "#8A8D91",
    "caixilho": "#ECECEA",
    "aluminio": "#B9BDC2",
    "pedra": "#E3DDD2",
    "luminaria": "#FFF6E8",
    "piso_frio": "#D6D1C8",
    "piso_polido": "#E6E1D8",
    "inox": "#B9BCC0",
    "vidro_preto": "#1C1D20",
    "escada": "#CFC8BC",
    "reboco": "#F1EDE6",
    "granito": "#2E2B29",
    "fuligem": "#1A1716",
    "lenha": "#7A5236",
    "pa_teto": "#8B6B4F",
}
CORES_MOVEIS = {
    "pia": "#F2F0EC",
    "beliche": "#B08968",
    "aparador": "#8B6B4F",
    "painel_tv": "#7A5C44",
    "cadeira_escritorio": "#3A3A3A",
    "puff": "#9C8C7A",
    "maquina_lavar": "#F4F4F2",
    "tanque": "#F4F4F2",
    "secadora": "#F4F4F2",
    "cestos": "#F3F2EE",
    "varao": "#F4F4F2",
    "quadros": "#EDEBE6",
    "prato": "#E9E4DA",
    "talheres": "#EFEBE3",
    "lugar_posto": "#D9D2C4",
    "livros": "#2F4858",
    "vaso_decorativo": "#D8CDBB",
    "escultura": "#C9A36A",
    "vela": "#F1E9DA",
    "porta_retrato": "#2B2826",
    "quadro": "#2B2826",
    "espelho": "#2B2826",
    "relogio_parede": "#2B2826",
    "prato_parede": "#2F4858",
    "prateleira_parede": "#A97B50",
    "frontao": "#CFC7BA",
    "lavatorio": "#F2F0EC",
    "vaso": "#FBFBFA",
    "box": "#D8D4CC",
    "fogao": "#D9DBDE",
    "geladeira": "#E9EAEC",
    "cama": "#8B6B4F",
    "guarda_roupa": "#F2F0EC",
    "armario": "#F2F0EC",
    "comoda": "#C9A27E",
    "criado_mudo": "#C9A27E",
    "estante": "#B08968",
    "sapateira": "#F2F0EC",
    "sofa": "#7D8B99",
    "poltrona": "#A1866F",
    "cadeira": "#4A4A4A",
    "banco": "#9C8C7A",
    "mesa": "#9C7653",
    "escrivaninha": "#D8CFC4",
    "penteadeira": "#E8E2DA",
    "rack": "#6F5846",
    "tv": "#151515",
    "berco": "#FFFFFF",
    "monitor": "#1A1A1A",
    "notebook": "#A7ABB0",
    "computador": "#1E1E1E",
    "teclado": "#2C2C2C",
    "impressora": "#E6E6E4",
    "churrasqueira": "#A4583D",
    "balcao": "#EFECE6",
    "painel_ripado": "#8A5A35",
    "nicho_iluminado": "#37383B",
    "forro_spots": "#37383B",
    "coifa": "#B9BCC0",
    "forno": "#B9BCC0",
    "ar_condicionado": "#F6F6F4",
    "ventilador_teto": "#EEECE7",
    "ventilador": "#F2F2F0",
}
CORES_MODELO = {
    ("churrasqueira", "revestida_100"): "#45464A",
    ("frontao", "preto"): "#141415",
    ("fechamento", "grafite"): "#37383B",
    ("sofa", "sofa_cama_3"): "#A8978A",
    ("sofa", "sofa_cama_3_aberto"): "#A8978A",
}
"""Modelo com cor própria, diferente da do tipo (e sem a textura dele; o sofá segue tecido)."""
COR_MOVEL_GENERICO = "#B5B0A8"

TEXTURA_MOVEL = {
    "cama": "madeira",
    "comoda": "madeira",
    "criado_mudo": "madeira",
    "estante": "madeira",
    "mesa": "madeira",
    "rack": "madeira",
    "banco": "madeira",
    "sofa": "tecido",
    "poltrona": "tecido",
    "beliche": "madeira",
    "aparador": "madeira",
    "painel_tv": "madeira",
    "puff": "tecido",
    "churrasqueira": "tijolo",
    "painel_ripado": "madeira_lisa",
}
"""Textura procedural por tipo de móvel (o que não está aqui é MDF liso, ex.: guarda-roupa
branco). A cor continua vindo da variação/catálogo."""
PISO_FRIO = {"banheiro", "lavabo", "cozinha", "area_servico", "varanda", "garagem"}


def _maior_poligono(g: BaseGeometry) -> Polygon | None:
    if isinstance(g, Polygon):
        return g
    partes = [p for p in getattr(g, "geoms", []) if isinstance(p, Polygon)]
    return max(partes, key=lambda p: p.area) if partes else None


def textura_piso(comodo: Comodo) -> str:
    """Pelo acabamento escrito no cômodo (``piso``) ou, sem ele, pelo tipo do cômodo."""
    texto = (comodo.piso or "").lower()
    if any(p in texto for p in ("porcel", "cerâm", "ceram", "pedra", "granito", "mármore")):
        return "porcelanato"
    if any(p in texto for p in ("madeira", "laminado", "taco", "vinílico", "vinilico", "tacos")):
        return "madeira"
    return "porcelanato" if comodo.tipo in PISO_FRIO else "madeira"


def piso_polido(comodo: Comodo) -> bool:
    """Porcelanato polido (espelhado), se o acabamento do piso disser."""
    return "polid" in (comodo.piso or "").lower()


RUGOSIDADE = {"polido": 0.06, "acetinado": 0.3, "fosco": 0.65}
"""Brilho de cada acabamento de piso e revestimento."""
ESPESSURA_REVESTIMENTO = 8.0
"""Quanto a cerâmica avança sobre a face da parede no 3D (mm)."""
ALTURA_RIPA = 40.0
"""Ripa do forro ripado, em pé (mm)."""


def _escurecer(cor: str, fator: float) -> str:
    """Mesma cor, mais escura (rejunte, frestas, fundo do ripado)."""
    return "#" + "".join(f"{round(int(cor[i : i + 2], 16) * fator):02X}" for i in (1, 3, 5))


LUZ_W_M2 = 2.5
"""Luz de área no teto, por m² do cômodo (preenchimento; a luz do dia vem da janela)."""
LUZ_FRACAO = 0.25
"""Tamanho da luz do teto (fração do cômodo): menor = mais sombra e profundidade."""
SOL_W_M2 = 4.0
"""Sol (luz do dia) entrando pela janela; com o AgX os claros não estouram."""
CEU = {"tipo": "ceu", "cor": "#E4EAF0", "alto": "#9DBBDB", "energia": 1.0}
"""Céu de dia: claro no horizonte, azul no alto; é a luz suave que entra pela janela."""
ALTURA_CAMERA = 1300
"""Câmera de fotógrafo de imóvel: na altura do peito e nivelada (verticais retas)."""
DESLOCAMENTO = -0.12
SENSOR_MM = 36.0
"""Largura do sensor da câmera do Blender (lente em mm sobre ela dá o ângulo de visão)."""
PERTO = 1500
"""Móvel alto a menos disto (mm) na frente da câmera tapa a foto."""
VAO_LARGO = 1500
"""Vão sem folha a partir desta largura (mm) integra os dois cômodos."""
DISTANCIA_INTEGRADA = 4800
"""Até onde (mm do centro do cômodo) a câmera recua no cômodo ao lado."""
ALTURA_INTEGRADA = 1550
"""Na altura dos olhos: passa por cima da mesa e do balcão que dividem os ambientes."""
PERTO_BAIXO = 800
"""Móvel baixo (cama, sofá, mesa) a menos disto na maior parte do quadro: foto só de colchão."""
"""Deslocamento vertical da lente (fração do quadro): mais piso na foto sem inclinar."""
FOLGA_CAMERA = 400
"""Distância mínima (mm) da câmera da perspectiva até paredes, móveis e giro de porta."""


def _coords(pol: Polygon) -> list[list[float]]:
    pts = list(orient(pol, sign=1.0).exterior.coords)[:-1]
    return [[round(x, 1), round(y, 1)] for x, y in pts]


def _lamina(
    pontos: list[tuple[float, float, float, float]], espessura: float
) -> tuple[list[tuple[float, float, float]], list[list[int]]]:
    """Chapa em pé ao longo de uma linha da planta: cada ponto ``(x, y, z0, z1)`` com a base
    e o topo dele (podem subir e descer: corrimão inclinado, vidro em degrau). Dois pontos
    seguidos no mesmo lugar fazem o degrau da base. Volta vértices e faces (de fora)."""
    h = espessura / 2
    n = len(pontos)

    def direcao(i: int, j: int) -> tuple[float, float] | None:
        dx, dy = pontos[j][0] - pontos[i][0], pontos[j][1] - pontos[i][1]
        d = math.hypot(dx, dy)
        return (dx / d, dy / d) if d > 0.5 else None

    verts: list[tuple[float, float, float]] = []
    for i, (x, y, z0, z1) in enumerate(pontos):
        antes = next((u for k in range(i, 0, -1) if (u := direcao(k - 1, k))), None)
        depois = next((u for k in range(i, n - 1) if (u := direcao(k, k + 1))), None)
        a, b = antes or depois, depois or antes
        if a is None or b is None:
            return [], []
        tx, ty = a[0] + b[0], a[1] + b[1]
        t = math.hypot(tx, ty) or 1.0
        tx, ty = tx / t, ty / t
        nx, ny = -ty, tx  # à esquerda de quem anda pela linha
        k = h / max(0.5, nx * -a[1] + ny * a[0])  # meia-esquadria (limita na quina fechada)
        verts += [(x + nx * k, y + ny * k, z0), (x - nx * k, y - ny * k, z0),
                  (x + nx * k, y + ny * k, z1), (x - nx * k, y - ny * k, z1)]  # fmt: skip
    faces: list[list[int]] = []
    for i in range(n - 1):
        e0, d0, e1, d1 = 4 * i, 4 * i + 1, 4 * i + 2, 4 * i + 3
        f0, g0, f1, g1 = e0 + 4, d0 + 4, e1 + 4, d1 + 4
        faces += [[e0, f0, f1, e1], [d0, d1, g1, g0], [e1, f1, g1, d1], [e0, d0, g0, f0]]
    faces += [[0, 2, 3, 1], [4 * n - 4, 4 * n - 3, 4 * n - 1, 4 * n - 2]]
    return verts, [f[::-1] for f in faces]  # montadas por dentro: vira para fora


def _poligonos(geom: BaseGeometry) -> list[Polygon]:
    if geom.is_empty:
        return []
    if isinstance(geom, Polygon):
        return [geom]
    return [g for g in getattr(geom, "geoms", []) if isinstance(g, Polygon) and g.area > 1]


def _sem_furos(pol: Polygon) -> list[Polygon]:
    """Pedaços sem buraco (o prisma só leva o contorno de fora): corta numa vertical pelo
    meio de cada furo até não sobrar nenhum (laje com o vão da escada, por exemplo)."""
    if not pol.interiors:
        return [pol]
    x = Polygon(pol.interiors[0]).centroid.x
    x0, y0, x1, y1 = pol.bounds
    pedacos = []
    for a, b in ((x0 - 1, x), (x, x1 + 1)):
        for p in _poligonos(pol.intersection(shapely_box(a, y0 - 1, b, y1 + 1))):
            pedacos += _sem_furos(p)
    return pedacos


CORTE_SUPERIOR = 120.0
"""Altura (mm) das paredes do lado da câmera na vista de cima do cômodo (o resto sai)."""


def _grade(limites: tuple[float, float, float, float]) -> list[tuple[float, float]]:
    """Pontos onde a câmera pode ficar: a cada 10 cm; em vão enorme, mais espaçados (no máximo
    200 por lado)."""
    x0, y0, x1, y1 = limites
    passo = max(100.0, (x1 - x0) / 200, (y1 - y0) / 200)
    return [
        (x0 + i * passo, y0 + j * passo)
        for i in range(int((x1 - x0) / passo) + 1)
        for j in range(int((y1 - y0) / passo) + 1)
    ]


@dataclass
class _PecasParede:
    """O que uma parede gerou na cena (fatias das listas) e o corpo dela sem os vãos."""

    p0: int
    p1: int
    c0: int
    c1: int
    cheio: list[Polygon]
    material: str


class _Cena:
    def __init__(
        self,
        carregado: ProjetoCarregado,
        pav: Pavimento,
        comodo: Comodo,
        variacao: Variacao | None,
        no_pavimento: bool = False,
        decorar: bool = False,
    ) -> None:
        """``no_pavimento``: o cômodo é parte da cena do pavimento inteiro — nomes de
        piso, teto, rodapé e móveis levam o id do cômodo (não colidem com os vizinhos)."""
        self.pav = pav
        self.carregado = carregado
        self.projeto = carregado.projeto
        self.comodo = comodo
        self.no_pavimento = no_pavimento
        self.teto_na_foto = not no_pavimento
        """O teto some só na vista de cima (o pavimento inteiro é visto sempre de fora)."""
        self.decorar = decorar
        """Decoração automática só na foto (cortina, tapete, quadros...): ver ``decoracao``."""
        self.decoracao: list[Polygon] = []
        """Pegada no piso das peças da decoração (a câmera não fica dentro delas)."""
        self._cache_altos: BaseGeometry | None = None
        self._cache_baixos: BaseGeometry | None = None
        self.pe = (comodo.pe_direito or pav.pe_direito).valor
        util = geometria.poligono_util(pav, comodo)
        alvo = max(_poligonos(util), key=lambda g: g.area) if util is not None else None
        if alvo is None:
            raise ValueError(f"cômodo '{comodo.id}' não fecha; rode `interiores validar`")
        self.util: Polygon = alvo
        dados = carregado.dados_comodos.get(comodo.id)
        self.moveis: list[Movel] = list(dados.moveis) if dados else []
        self.cores = dict(CORES_PADRAO)
        self.cores_moveis: dict[str, str] = {}
        self.cores_paredes: dict[str, str] = {}
        self.cores_pecas: dict[str, dict[str, str]] = {}
        self.textura_piso = textura_piso(comodo)
        self.cor_forro = revestimentos.cor(comodo.forro) if comodo.forro else ""
        if self.textura_piso == "porcelanato":  # padrão do piso frio (madeira seria marrom)
            self.cores["piso"] = CORES_PADRAO["piso_polido" if piso_polido(comodo) else "piso_frio"]
        if comodo.revestimento_piso:
            self.cores["piso"] = revestimentos.cor(comodo.revestimento_piso)
        if variacao is not None:
            c = variacao.cores
            for chave in ("parede", "piso", "teto", "rodape"):
                valor = getattr(c, chave)
                if valor:
                    self.cores[chave] = valor
            self.cor_forro = c.teto or self.cor_forro  # o teto que se vê é o forro
            self.cores_moveis = dict(c.moveis)
            self.cores_paredes = dict(c.paredes)
            self.cores_pecas = {k: dict(v) for k, v in c.pecas.items()}
        self.prismas: list[dict[str, Any]] = []
        self.caixas: list[dict[str, Any]] = []
        self.malhas: list[dict[str, Any]] = []
        """Peças que não são extrusão vertical nem caixa (o corrimão inclinado)."""
        self.acoes: list[dict[str, Any]] = []
        """O que se mexe ou liga no 3D da tela (ver ``interacao``)."""
        self.materiais: dict[str, dict[str, Any]] = {}
        self.ocupado: BaseGeometry = Polygon()
        """Corpo das paredes já construídas (sem faces sobrepostas nas quinas)."""
        self.paredes_feitas: set[str] = set()
        self.portas_feitas: set[str] = set()
        """Portas de correr que abrem no meio já desenhadas (as folhas saem uma vez só)."""
        self.pecas_parede: dict[str, _PecasParede] = {}
        """Paredes já construídas: no pavimento, a parede entre dois cômodos sai uma vez."""
        self._marca: dict[str, str] = {}
        """``extras`` que toda peça criada agora leva (ver :meth:`marcando`)."""

    @contextmanager
    def marcando(self, **marca: str) -> Iterator[None]:
        """As peças criadas dentro do bloco levam ``marca`` nos ``extras`` (ex.: ``parede`` e
        ``abertura``: o visor isola uma porta/janela com o trecho de parede dela)."""
        antes = self._marca
        self._marca = {**antes, **marca}
        try:
            yield
        finally:
            self._marca = antes

    @contextmanager
    def agindo(
        self, id_: str, rotulo: str, *movimentos: Movimento, tipo: Tipo = "abrir", **dados: Any
    ) -> Iterator[None]:
        """As peças criadas no bloco fazem parte da ação ``id_``. Repetir a ação com outro
        movimento soma a ele (as duas folhas de uma porta, cada uma para um lado)."""
        atual = next((a for a in self.acoes if a["id"] == id_), None)
        n = len(atual["movimentos"]) if atual else 0
        nova = Acao(id_, rotulo, tipo, movimentos=movimentos, **dados).json()
        if atual:
            atual["movimentos"] += nova["movimentos"]
        else:
            self.acoes.append(nova)
        n = n if movimentos else max(0, n - 1)  # sem movimento novo: segue o último
        with self.marcando(acao=id_, mov=str(n)):
            yield

    def _n(self, nome: str) -> str:
        return f"{nome}-{self.comodo.id}" if self.no_pavimento else nome

    # -- materiais

    def material(self, nome: str, cor: str, **extra: Any) -> str:
        self.materiais.setdefault(nome, {"cor": cor, "rugosidade": 0.6, **extra})
        return nome

    def cor_movel(self, m: Movel) -> str:
        return (
            self.cores_moveis.get(m.id)
            or self.cores_moveis.get(m.tipo)
            or CORES_MODELO.get((m.tipo, m.modelo or ""))
            or CORES_MOVEIS.get(m.tipo, COR_MOVEL_GENERICO)
        )

    # -- primitivas

    def prisma(
        self, nome: str, pol: Polygon, z0: float, z1: float, material: str, **extra: Any
    ) -> None:
        if pol.area < 1 or z1 - z0 < 0.5:
            return
        if self._marca:
            extra["extras"] = {**self._marca, **extra.get("extras", {})}
        self.prismas.append(
            {
                "nome": nome,
                "contorno": _coords(pol),
                "z0": z0,
                "z1": z1,
                "material": material,
                **extra,
            }
        )

    def malha(
        self,
        nome: str,
        vertices: list[tuple[float, float, float]],
        faces: list[list[int]],
        material: str,
        suave: bool = False,
        extras: dict[str, str] | None = None,
    ) -> None:
        """Malha livre (mm, z para cima); faces com os vértices em volta, de fora. ``suave``:
        superfície curva, a luz passa lisa de uma face para a outra."""
        if not faces:
            return
        extras = {**self._marca, **(extras or {})}
        self.malhas.append(
            {
                "nome": nome,
                "vertices": [[round(v, 1) for v in p] for p in vertices],
                "faces": faces,
                "material": material,
                **({"suave": True} if suave else {}),
                **({"extras": extras} if extras else {}),
            }
        )

    def caixa(
        self,
        nome: str,
        centro: tuple[float, float, float],
        tamanho: tuple[float, float, float],
        rotacao: float,
        material: str,
        chanfro: float = 0.0,
        oculto_em: list[str] | None = None,
        extras: dict[str, str] | None = None,
    ) -> None:
        """``extras``: vão para o .glb (ex.: ``movel`` e ``parte``, para o visor pintar)."""
        if min(tamanho) <= 0:
            return
        if self._marca:
            extras = {**self._marca, **(extras or {})}
        self.caixas.append(
            {
                "nome": nome,
                "centro": [round(v, 1) for v in centro],
                "tamanho": [round(v, 1) for v in tamanho],
                "rotacao": rotacao,
                "material": material,
                **({"chanfro": chanfro} if chanfro else {}),
                **({"oculto_em": oculto_em} if oculto_em else {}),
                **({"extras": extras} if extras else {}),
            }
        )

    # -- arquitetura

    def _mat_revestimento(
        self, nome: str, r: Revestimento, cor: str, origem: tuple[float, float, float],
        parede: float | None = None,
    ) -> str:  # fmt: skip
        """Material com o desenho das peças (``placa``), que o Blender e o visor desenham igual.
        ``origem``: de onde a primeira peça sai; ``parede``: direção da face, em graus
        (``None`` = deitado, no piso)."""
        tipo = revestimentos.TIPOS[r.tipo]
        comprimento = float(r.comprimento.valor) if r.comprimento else 0.0
        largura = float(r.largura.valor) if r.largura else 0.0
        jeito = revestimentos.assentamento(r)
        return self.material(
            nome, cor, textura="placa",
            rugosidade=RUGOSIDADE[revestimentos.acabamento(r)],
            placa={
                "desenho": tipo.desenho, "comprimento": comprimento, "largura": largura,
                "junta": float(tipo.junta), "cor_junta": r.rejunte or _escurecer(cor, 0.72),
                "desloca": 0.5 if jeito == "amarrado" else 0.0, "mancha": tipo.mancha,
                "angulo": (45.0 if jeito == "diagonal" else 0.0) + (90.0 if r.girar else 0.0),
                "origem": [round(v, 1) for v in origem], "parede": parede,
            },
        )  # fmt: skip

    def _mat_reguas(self, forro: Forro) -> str:
        """Réguas do forro de madeira ou PVC, ao longo do lado maior do cômodo."""
        tipo = revestimentos.FORROS[forro.tipo]
        regua = float(forro.regua.valor if forro.regua else tipo.regua or 100)
        x0, y0, _, _ = self.util.bounds
        madeira = forro.tipo != "pvc"
        return self.material(
            self._n("forro"), self.cor_forro, textura="placa", rugosidade=0.45,
            placa={
                "desenho": "tabua" if madeira else "placa",
                "comprimento": 2400.0 if madeira else 6000.0, "largura": regua,
                "junta": 0.0 if forro.tipo == "ripado" else 4.0,
                "cor_junta": _escurecer(self.cor_forro, 0.45 if madeira else 0.72),
                "desloca": 0.5, "mancha": 0.08 if madeira else 0.0,
                "angulo": self._sentido_forro(forro),
                "origem": [round(x0, 1), round(y0, 1), 0.0], "parede": None,
            },
        )  # fmt: skip

    def _sentido_forro(self, forro: Forro) -> float:
        x0, y0, x1, y1 = self.util.bounds
        return 90.0 if (y1 - y0 > x1 - x0) != forro.girar else 0.0

    def _mat_piso(self) -> str:
        if self.comodo.revestimento_piso:
            x0, y0, _, _ = self.util.bounds
            return self._mat_revestimento(
                self._n("piso"), self.comodo.revestimento_piso, self.cores["piso"], (x0, y0, 0.0)
            )
        return self.material(
            self._n("piso"),
            self.cores["piso"],
            textura=self.textura_piso,
            rugosidade=0.06 if piso_polido(self.comodo) else 0.45,
        )

    def piso_teto(self) -> None:
        piso = self._mat_piso()
        # o vão da escada que sobe do andar de baixo fura o piso deste
        abaixo = geometria.pavimento_abaixo(self.projeto, self.pav)
        chao: BaseGeometry = self.util
        for vao in geometria.furos_de_escada(abaixo) if abaixo is not None else []:
            chao = chao.difference(vao)
        pedacos = [q for p in _poligonos(chao) for q in _sem_furos(p)]
        for pol in pedacos:  # mesmo nome em todos: é por ele que a tela pinta o piso
            self.prisma(self._n("piso"), pol, -20, 0, piso)
        self.forro()
        if self._laje_cobre():
            return  # a laje faz o teto (ver :meth:`vigas_e_lajes`)
        teto = self.material("teto", self.cores["teto"])
        self.prisma(
            self._n("teto"), self.util, self.pe, self.pe + 20, teto, oculto_em=self._oculto_teto
        )

    def forro(self) -> None:
        """Forro abaixo da laje: gesso (liso, com tabica ou com sanca), lambri, ripado ou PVC.
        Some com o teto nas vistas de cima."""
        f = self.comodo.forro
        if f is None:
            return
        z = revestimentos.altura_forro(self.pav, self.comodo)
        if z <= 0:
            return
        oculto = self._oculto_teto
        area: BaseGeometry = self.util
        for vao in geometria.furos_de_escada(self.pav):  # por onde a escada sobe
            area = area.difference(vao)

        def por(g: BaseGeometry, z0: float, z1: float, mat: str, nome: str = "forro") -> None:
            for pol in (q for p in _poligonos(g) for q in _sem_furos(p)):
                self.prisma(self._n(nome), pol, z0, z1, mat, oculto_em=oculto)

        if f.tipo == "ripado":
            ripa = float(f.regua.valor if f.regua else revestimentos.FORROS["ripado"].regua or 30)
            fundo = self.material("forro_fundo", _escurecer(self.cor_forro, 0.3), rugosidade=0.9)
            por(area, z + ALTURA_RIPA, z + ALTURA_RIPA + 10, fundo, "forro-fundo")
            mat = self._mat_reguas(f)
            x0, y0, x1, y1 = self.util.bounds
            deitada = self._sentido_forro(f) == 0.0
            a, fim = (y0, y1) if deitada else (x0, x1)
            while a < fim:  # ripa, vão do mesmo tamanho, ripa...
                b = a + ripa
                faixa = shapely_box(x0, a, x1, b) if deitada else shapely_box(a, y0, b, y1)
                por(area.intersection(faixa), z, z + ALTURA_RIPA, mat)
                a = b + ripa
            return
        if f.tipo in ("madeira", "pvc"):
            por(area, z, z + 12, self._mat_reguas(f))
            return
        gesso = self.material(self._n("forro"), self.cor_forro, rugosidade=0.85)
        miolo = revestimentos.miolo_da_sanca(self.util) if f.borda == "sanca" else None
        if f.borda == "tabica":
            por(area.buffer(-revestimentos.TABICA, join_style="mitre"), z, z + 13, gesso)
        elif miolo is None:
            por(area, z, z + 13, gesso)
        else:
            por(area.difference(miolo), z, z + 60, gesso)
            # fita de led na aba, virada para o meio
            led = self.material("led_sanca", "#FFE2B8", emissao=6.0)
            fita = miolo.difference(miolo.buffer(-8, join_style="mitre")).intersection(area)
            por(fita, z + 35, z + 55, led, "forro-led")

    def revestimentos_(self) -> None:
        """Cerâmica (ou pedra, madeira...) na face das paredes voltada para o cômodo, como uma
        placa fina por cima da parede, já sem os vãos."""
        e = ESPESSURA_REVESTIMENTO
        anel = self.util.difference(self.util.buffer(-e, join_style="mitre"))
        for i, f in enumerate(revestimentos.faces(self.pav, self.comodo)):
            tam = math.dist(f.p, f.q)
            ux, uy = (f.q[0] - f.p[0]) / tam, (f.q[1] - f.p[1]) / tam
            z0 = min(r.z0 for r in f.retangulos)
            mat = self._mat_revestimento(
                self._n(f"revestimento-{f.parede}-{i}"), f.revestimento,
                revestimentos.cor(f.revestimento), (*f.p, z0), math.degrees(math.atan2(uy, ux)),
            )  # fmt: skip
            for k, r in enumerate(f.retangulos):
                # nas pontas da face avança a espessura: fecha a quina viva de um "L"
                s0 = r.s0 - (e if r.s0 < 1 else 0)
                s1 = r.s1 + (e if r.s1 > tam - 1 else 0)
                cantos = [(s0, -1.0), (s1, -1.0), (s1, e + 1), (s0, e + 1)]
                faixa = Polygon(
                    [(f.p[0] + ux * s - uy * d, f.p[1] + uy * s + ux * d) for s, d in cantos]
                )
                with self.marcando(parede=f.parede, revestimento="1"):
                    for pol in _poligonos(anel.intersection(faixa)):
                        nome = self._n(f"revestimento-{f.parede}-{i}-{k}")
                        self.prisma(nome, pol, r.z0, r.z1, mat)

    def _teto_em(self, ponto: Point) -> float:
        """Altura do teto que se vê naquele ponto: o forro ou, fora dele, a laje."""
        f = self.comodo.forro
        area = revestimentos.area_rebaixada(f, self.util) if f else None
        if area is not None and area.contains(ponto):
            return revestimentos.altura_forro(self.pav, self.comodo)
        return float(self.pe)

    @property
    def _oculto_teto(self) -> list[str]:
        """Vistas onde o teto (e a laje e as vigas) some: no pavimento as duas vistas são de
        fora, por cima."""
        return ["superior"] if self.teto_na_foto else ["superior", "perspectiva"]

    def _laje_cobre(self) -> bool:
        """Alguma laje do pavimento cobre (quase todo) este cômodo."""
        for e in self.pav.estrutura:
            if isinstance(e, Laje):
                g = geometria.poligono_estrutura(self.pav, e)
                if g is not None and g.intersection(self.util).area >= 0.5 * self.util.area:
                    return True
        return False

    # -- estrutura

    def _recorte(self) -> BaseGeometry | None:
        """Na cena do cômodo, só a estrutura em volta dele (com a espessura das paredes);
        no pavimento, tudo."""
        if self.no_pavimento:
            return None
        esp = max((p.espessura.valor for p in self.pav.paredes), default=150)
        return self.util.buffer(esp, join_style="mitre")

    def pilares(self) -> None:
        """Pilares do piso ao pé-direito, antes das paredes: a parede sai recortada em volta
        (faces sobrepostas saem pretas no render)."""
        mat = self.material("parede", self.cores["parede"], rugosidade=0.85, textura="pintura")
        recorte, pe = self._recorte(), float(self.pav.pe_direito.valor)
        for e in self.pav.estrutura:
            if not isinstance(e, Pilar):
                continue
            g = geometria.poligono_estrutura(self.pav, e)
            if g is None or (recorte is not None and not recorte.intersects(g)):
                continue
            with self.marcando(estrutura=e.id):
                self.prisma(f"pilar-{e.id}", g, 0, pe, mat)
            self.ocupado = self.ocupado.union(g)

    def escadas_(self) -> None:
        """Escada de alvenaria maciça: cada degrau (e o patamar) cheio do piso até o topo dele;
        no caracol, o núcleo do piso à chegada."""
        recorte = self._recorte()
        pedra = self.material("escada", CORES_PADRAO["escada"], rugosidade=0.6)
        for e in self.pav.estrutura:
            if not isinstance(e, Escada):
                continue
            calc = escadas.calcular(self.pav, e)
            if recorte is not None and not recorte.intersects(calc.contorno):
                continue
            with self.marcando(estrutura=e.id):
                for d in calc.degraus:
                    self.prisma(f"degrau-{e.id}-{d.numero}", d.poligono, 0, d.z, pedra)
                if calc.nucleo is not None:
                    self.prisma(f"nucleo-{e.id}", calc.nucleo, 0, calc.desnivel, pedra)
                self.guarda_corpo(e.id, escadas.perfil_guarda_corpo(self.pav, e, self._paredes()))
        # o vão da escada que sobe do andar de baixo ganha guarda-corpo em volta
        abaixo = geometria.pavimento_abaixo(self.projeto, self.pav)
        if abaixo is None:
            return
        for e in abaixo.estrutura:
            if not isinstance(e, Escada):
                continue
            trechos = escadas.guarda_corpo_do_vao(abaixo, e, self._paredes())
            perfis = [
                [escadas.PontoPerfil(x, y, 0.0, 0.0) for x, y in t.linha.coords]
                for t in trechos
                if recorte is None or recorte.intersects(t.linha)
            ]
            with self.marcando(estrutura=f"vao-{e.id}"):
                self.guarda_corpo(f"vao-{e.id}", perfis)

    def _paredes(self) -> BaseGeometry:
        return geometria.corpos_paredes(self.pav)

    def guarda_corpo(self, nome: str, perfis: list[list[escadas.PontoPerfil]]) -> None:
        """Vidro (1 cm) do piso de cada degrau até o corrimão, e corrimão de metal (4 × 5 cm)
        inclinado, a 1,10 m da linha dos bocéis (em volta do vão: do piso)."""
        vidro = self.material("vidro", CORES_PADRAO["vidro"], vidro=True)
        metal = self.material("metal", CORES_PADRAO["metal"], rugosidade=0.3, metal=True)
        topo = escadas.ALTURA_GUARDA_CORPO
        for i, perfil in enumerate(perfis):
            n = f"guarda-corpo-{nome}-{i}"
            painel = [(q.x, q.y, q.piso, q.linha + topo - CORRIMAO) for q in perfil]
            self.malha(f"{n}-vidro", *_lamina(painel, 10), vidro)
            # o corrimão segue só a linha dos bocéis (sem os pontos repetidos do degrau)
            liso = [
                q
                for k, q in enumerate(perfil)
                if k == 0 or (q.x, q.y) != (perfil[k - 1].x, perfil[k - 1].y)
            ]
            barra = [(q.x, q.y, q.linha + topo - CORRIMAO, q.linha + topo) for q in liso]
            self.malha(f"{n}-corrimao", *_lamina(barra, GUARDA_CORPO), metal)

    def vigas_e_lajes(self) -> None:
        """Vigas (só o trecho fora das paredes: dentro delas não aparece) descendo da laje, e
        lajes do pé-direito para cima, no lugar do teto (somem nas vistas de cima)."""
        recorte, pe = self._recorte(), float(self.pav.pe_direito.valor)
        paredes = unary_union(
            [geometria.corpo(p) for p in self.pav.paredes if geometria.comprimento(p) > 0]
        )
        parede = self.material("parede", self.cores["parede"], rugosidade=0.85, textura="pintura")
        teto = self.material("teto", self.cores["teto"])
        oculto = self._oculto_teto
        for e in self.pav.estrutura:
            if isinstance(e, Pilar | Escada | Envidracamento):
                continue
            g: BaseGeometry | None = geometria.poligono_estrutura(self.pav, e)
            if g is None:
                continue
            if recorte is not None:
                g = g.intersection(recorte)
            with self.marcando(estrutura=e.id):
                if isinstance(e, Laje):
                    pedacos = [q for p in _poligonos(g) for q in _sem_furos(p)]
                    for i, pol in enumerate(pedacos):
                        z1 = pe + e.espessura.valor
                        self.prisma(f"laje-{e.id}-{i}", pol, pe, z1, teto, oculto_em=oculto)
                else:
                    z0 = pe - e.altura.valor
                    for i, pol in enumerate(_poligonos(g.difference(paredes))):
                        self.prisma(f"viga-{e.id}-{i}", pol, z0, pe, parede, oculto_em=oculto)

    def paredes(self, ids: list[str] | None = None) -> None:
        """Paredes do cômodo (ou as ``ids`` pedidas) com os vãos, caixilhos e portas."""
        geral = self.material("parede", self.cores["parede"], rugosidade=0.85, textura="pintura")
        mat_vidro = self.material("vidro", CORES_PADRAO["vidro"], vidro=True)
        for pid in self.comodo.paredes if ids is None else ids:
            parede = self.pav.parede(pid)
            if parede is None or geometria.comprimento(parede) == 0:
                continue
            if pid in self.paredes_feitas:  # já saiu pelo cômodo vizinho: só a folha da porta
                for ab in self.pav.aberturas:
                    if ab.parede == pid and isinstance(ab, Porta):
                        with self.marcando(parede=pid, abertura=ab.id):
                            self.porta(ab, parede)
                continue
            self.paredes_feitas.add(pid)
            ini_p, ini_c = len(self.prismas), len(self.caixas)
            altura = float(parede.altura.valor) if parede.altura else float(self.pe)
            cor = self.cores_paredes.get(pid)  # parede de destaque
            mat = (
                self.material(f"parede-{pid}", cor, rugosidade=0.85, textura="pintura")
                if cor
                else geral
            )
            # cada parede perde o que as anteriores já ocupam: sem faces sobrepostas nas
            # quinas (no render elas brigam e saem pretas)
            inteiro = geometria.corpo(parede)
            corpo = inteiro.difference(self.ocupado)
            self.ocupado = self.ocupado.union(inteiro)
            u, n = geometria.direcao(parede)
            meia = parede.espessura.valor / 2 + 1
            vaos: list[tuple[Polygon, Porta | Janela]] = []
            for ab in self.pav.vaos():  # envidraçamento também abre a parede
                if ab.parede != pid:
                    continue
                d0, larg = ab.distancia_inicio.valor, ab.largura.valor
                a = (parede.inicio[0] + u[0] * d0, parede.inicio[1] + u[1] * d0)
                b = (a[0] + u[0] * larg, a[1] + u[1] * larg)
                vao = Polygon(
                    [
                        (a[0] + n[0] * meia, a[1] + n[1] * meia),
                        (b[0] + n[0] * meia, b[1] + n[1] * meia),
                        (b[0] - n[0] * meia, b[1] - n[1] * meia),
                        (a[0] - n[0] * meia, a[1] - n[1] * meia),
                    ]
                )
                envelope = vao.intersection(inteiro).envelope
                if isinstance(envelope, Polygon):
                    vaos.append((envelope, ab))
            cheio = corpo.difference(unary_union([v for v, _ in vaos])) if vaos else corpo
            with self.marcando(parede=pid):
                for i, pol in enumerate(_poligonos(cheio)):
                    self.prisma(f"parede-{pid}-{i}", pol, 0, altura, mat)
            for vao, ab in vaos:
                with self.marcando(parede=pid, abertura=ab.id):
                    self._vao(parede, vao, ab, corpo, altura, mat, mat_vidro)
            self.pecas_parede[pid] = _PecasParede(
                ini_p, len(self.prismas), ini_c, len(self.caixas), _poligonos(cheio), mat
            )

    def _vao(
        self, parede: Any, vao: Polygon, ab: Porta | Janela, corpo: BaseGeometry,
        altura: float, mat: str, mat_vidro: str,
    ) -> None:  # fmt: skip
        """Peças de um vão: peitoril, vidro e caixilho (janela) ou folha e batente (porta),
        e a verga em cima."""
        vao_aqui = vao.intersection(corpo)
        env = self.pav.envidracamento(ab.id)
        if env is not None:
            self.envidracamento(env, parede, vao_aqui, mat, mat_vidro)
            return
        if isinstance(ab, Janela):
            pe, topo = float(ab.peitoril.valor), float(ab.peitoril.valor + ab.altura.valor)
            for pol in _poligonos(vao_aqui):
                self.prisma(f"peitoril-{ab.id}", pol, 0, pe, mat)
            if ab.abertura in (None, "fixa"):  # as que abrem têm um vidro em cada folha
                vidro = vao.intersection(geometria.eixo(parede).buffer(8, cap_style="flat"))
                for pol in _poligonos(vidro):
                    self.prisma(f"vidro-{ab.id}", pol, pe, topo, mat_vidro)
            self.caixilho(ab, parede, pe, topo)
            self.guarnicao(ab, parede, pe, topo)
        else:
            topo = float(ab.altura.valor)
            for pol in _poligonos(vao_aqui):  # o piso passa pelo vão (soleira)
                self.prisma(f"soleira-{ab.id}", pol, -20, 0, self._mat_piso())
            self.porta(ab, parede)
            self.batente(ab, parede)
            self.guarnicao(ab, parede, 0.0, topo)
        if topo >= altura:  # vão até o teto: sem verga
            return
        for pol in _poligonos(vao_aqui):
            self.prisma(f"verga-{ab.id}", pol, topo, altura, mat)

    def envidracamento(
        self, e: Envidracamento, parede: Any, vao_aqui: BaseGeometry, mat: str, mat_vidro: str
    ) -> None:
        """Varanda de vidro no trecho: guarda-corpo (painéis de vidro entre montantes de
        alumínio, perfil embaixo e corrimão em cima, ou a mureta) e, se não for sacada aberta,
        as folhas retráteis fechadas no eixo (vidro sem caixilho, perfil fino embaixo e em
        cima) e o trilho de cima, no alto da parede."""
        alu = self.material("aluminio", CORES_PADRAO["aluminio"], rugosidade=0.3, metal=True)
        topo = float(parede.altura.valor) if parede.altura else float(self.pe)
        d0, larg = float(e.distancia_inicio.valor) + 2, float(e.largura.valor) - 4
        meio = d0 + larg / 2
        h = float(e.altura_base)
        vidro = envidracamento.VIDRO
        if e.guarda_corpo == "alvenaria":
            for pol in _poligonos(vao_aqui):
                self.prisma(f"mureta-{e.id}", pol, 0, h, mat)
            base = h
        elif e.guarda_corpo == "vidro":
            self._no_vao(parede, meio, 0, 15, (larg, 40, 30), f"perfil-{e.id}-base", alu, 3)
            lado = envidracamento.MONTANTE
            postes = [float(e.distancia_inicio.valor) + x for x in envidracamento.montantes(e)]
            for i, x in enumerate(postes):
                self._no_vao(
                    parede, x, 0, (30 + h) / 2, (lado, lado, h - 30), f"montante-{e.id}-{i}",
                    alu, 3,
                )  # fmt: skip
            for i, (xa, xb) in enumerate(pairwise(postes)):
                x0, x1 = xa + lado / 2 + 15, xb - lado / 2 - 15  # 15 mm de folga p/ o montante
                self._no_vao(
                    parede, (x0 + x1) / 2, 0, (30 + h - 50) / 2 + 10, (x1 - x0, vidro, h - 100),
                    f"guarda-corpo-{e.id}-vidro-{i}", mat_vidro,
                )  # fmt: skip
            base = h - 25
        else:
            base = 0.0
        if e.em_cima == "aberto":  # sacada aberta: só o corrimão em cima do guarda-corpo
            if e.guarda_corpo == "vidro":
                self._no_vao(
                    parede, meio, 0, base, (larg, 70, 50), f"perfil-{e.id}-corrimao", alu, 8
                )
            return
        # trilho de baixo das folhas (no guarda-corpo de vidro, é o corrimão)
        alto_trilho = 50.0 if e.guarda_corpo == "vidro" else 30.0
        self._no_vao(
            parede, meio, 0, base + alto_trilho / 2, (larg, 60, alto_trilho),
            f"perfil-{e.id}-trilho", alu, 4,
        )  # fmt: skip
        z0, z1 = base + alto_trilho + 4, topo - 44
        self._no_vao(parede, meio, 0, topo - 20, (larg, 50, 40), f"perfil-{e.id}-topo", alu, 3)
        if z1 - z0 < 100:
            return
        u, _ = geometria.direcao(parede)
        for i, (a, b) in enumerate(envidracamento.folhas(e)):
            x0, x1 = d0 + a + 2, d0 + min(b, larg) - 2
            xm = (x0 + x1) / 2
            # abre como cortina de vidro: cada folha corre até a ponta e gira, empilhada
            pivo = (parede.inicio[0] + u[0] * xm, parede.inicio[1] + u[1] * xm, 0.0)
            anda = d0 + 40 + i * 35 - xm
            abre = Movimento(pivo, angulo=90.0, vetor=(u[0] * anda, u[1] * anda, 0.0))
            with self.agindo(f"abertura/{e.id}", "Cortina de vidro", abre):
                self._no_vao(
                    parede, xm, 0, (z0 + z1) / 2, (x1 - x0, vidro, z1 - z0),
                    f"folha-{e.id}-{i}", mat_vidro,
                )  # fmt: skip
                for nome, z in (("b", z0 + 12), ("t", z1 - 12)):  # perfil fino onde ela corre
                    self._no_vao(
                        parede, xm, 0, z, (x1 - x0, vidro + 8, 24),
                        f"folha-{e.id}-{i}-{nome}", alu, 2,
                    )  # fmt: skip

    def cortar_paredes_da_frente(self, camera: dict[str, Any], outras: list[str]) -> None:
        """Vista de cima (oblíqua, de um canto): as paredes do lado da câmera escondem o que
        está encostado nelas. Nessa vista elas saem inteiras de cena e entram só "tocos" de
        ``CORTE_SUPERIOR`` mm (o contorno do cômodo continua), como numa maquete cortada.
        ``outras``: as outras vistas desta cena, onde os tocos não aparecem."""
        c = self.util.centroid
        dx, dy = camera["posicao"][0] - c.x, camera["posicao"][1] - c.y
        tam = math.hypot(dx, dy)
        if tam < 1:
            return  # câmera bem em cima: nada esconde nada
        dx, dy = dx / tam, dy / tam
        for pid, pecas in self.pecas_parede.items():
            parede = self.pav.parede(pid)
            if parede is None:
                continue
            _, n = geometria.direcao(parede)
            s = 1 if parede.lado_a == self.comodo.id else -1
            fora = (-n[0] * s, -n[1] * s)  # normal para fora do cômodo
            if fora[0] * dx + fora[1] * dy < 0.2:
                continue  # parede do fundo ou de lado: fica inteira
            placas = [
                p for p in self.prismas
                if (e := p.get("extras", {})).get("revestimento") and e.get("parede") == pid
            ]  # fmt: skip
            daqui = self.prismas[pecas.p0 : pecas.p1] + self.caixas[pecas.c0 : pecas.c1]
            for item in daqui + placas:
                item["oculto_em"] = [*item.get("oculto_em", []), "superior"]
            for i, pol in enumerate(pecas.cheio):
                extra = {"oculto_em": outras} if outras else {}
                self.prisma(
                    f"parede-{pid}-corte-{i}", pol, 0, CORTE_SUPERIOR, pecas.material, **extra
                )

    def _no_vao(
        self, parede: Any, ao_longo: float, para_dentro: float, z: float,
        tamanho: tuple[float, float, float], nome: str, material: str, chanfro: float = 0.0,
    ) -> None:  # fmt: skip
        """Caixa no referencial da parede: ``ao_longo`` do início, ``para_dentro`` do eixo
        (positivo = lado deste cômodo), ``z`` = meio da altura; tamanho (ao longo, fundo, alto)."""
        u, n = geometria.direcao(parede)
        s = 1 if parede.lado_a == self.comodo.id else -1
        x = parede.inicio[0] + u[0] * ao_longo + n[0] * s * para_dentro
        y = parede.inicio[1] + u[1] * ao_longo + n[1] * s * para_dentro
        ang = math.degrees(math.atan2(u[1], u[0]))
        self.caixa(nome, (x, y, z), tamanho, ang, material, chanfro)

    def caixilho(self, janela: Janela, parede: Any, pe: float, topo: float) -> None:
        """Caixilho (marco + montante nas janelas largas) e peitoril de pedra por dentro."""
        mat = self.material("caixilho", CORES_PADRAO["caixilho"], rugosidade=0.35)
        pedra = self.material("pedra", CORES_PADRAO["pedra"], rugosidade=0.4)
        # 2 mm para dentro das faces do vão: encostado nelas, as faces ficam no mesmo plano
        # e saem pretas no render
        d0, larg = janela.distancia_inicio.valor + 2, janela.largura.valor - 4
        pe, topo = pe + 2, topo - 2
        meio, e, f = d0 + larg / 2, 50.0, 60.0
        alt = topo - pe
        self._no_vao(parede, meio, 0, pe + e / 2, (larg, f, e), f"caixilho-{janela.id}-b", mat)
        self._no_vao(parede, meio, 0, topo - e / 2, (larg, f, e), f"caixilho-{janela.id}-t", mat)
        # montantes entre as travessas: peças sobrepostas com faces no mesmo plano saem
        # pretas no render (o Blender não sabe qual desenhar)
        vao = alt - 2 * e
        for lado, x in (("e", d0 + e / 2), ("d", d0 + larg - e / 2)):
            self._no_vao(
                parede, x, 0, pe + alt / 2, (e, f, vao), f"caixilho-{janela.id}-{lado}", mat
            )
        # sem tipo informado: como sempre foi (montante no meio só nas janelas largas)
        tipo = janela.abertura or "correr"
        folhas = janela.folhas or (2 if janela.abertura or larg > 900 else 1)
        if janela.abertura not in (None, "fixa"):
            self.folhas_janela(janela, parede, d0 + e, larg - 2 * e, pe + e, vao, folhas, mat)
        if tipo in ("correr", "abrir") and janela.abertura is None:
            for i in range(1, folhas):  # montantes entre as folhas
                x = d0 + larg * i / folhas
                self._no_vao(
                    parede, x, 0, pe + alt / 2, (40, f - 10, vao), f"caixilho-{janela.id}-m{i}", mat
                )
        elif tipo == "basculante":  # palhetas horizontais
            for i in (1, 2):
                z = pe + e + vao * i / 3
                self._no_vao(
                    parede,
                    meio,
                    0,
                    z,
                    (larg - 2 * e, f - 10, 30),
                    f"caixilho-{janela.id}-p{i}",
                    mat,
                )
        if janela.veneziana and tipo in ("correr", "abrir"):
            self.veneziana(janela, parede, d0, larg, pe, topo, e, f)
        if tipo == "basculante":  # puxador (as outras levam o delas na folha)
            metal = self.material("metal", CORES_PADRAO["metal"], rugosidade=0.3, metal=True)
            self._no_vao(
                parede,
                meio,
                f / 2 + 12,
                pe + e + 20,
                (90, 20, 18),
                f"caixilho-{janela.id}-px",
                metal,
                6,
            )
        fundo = parede.espessura.valor / 2 + 30
        self._no_vao(
            parede,
            meio,
            fundo / 2,
            pe - 10,
            (larg + 80, fundo, 20),
            f"soleira-{janela.id}",
            pedra,
            4,
        )

    def folhas_janela(
        self, janela: Janela, parede: Any, d0: float, larg: float, z0: float, alto: float,
        folhas: int, mat: str,
    ) -> None:  # fmt: skip
        """Vidro de cada folha, com o movimento dela: as de correr passam por trás das
        fixas, as de abrir giram para fora, o basculante e o maxim-ar tombam."""
        vidro = self.material("vidro", CORES_PADRAO["vidro"], vidro=True)
        metal = self.material("metal", CORES_PADRAO["metal"], rugosidade=0.3, metal=True)
        u, _ = geometria.direcao(parede)
        s = 1 if parede.lado_a == self.comodo.id else -1  # +1: a normal aponta para dentro
        acao, rotulo = f"abertura/{janela.id}", "Janela"
        eixo = (u[0], u[1], 0.0)

        def em(x: float, z: float) -> Vetor:
            return (parede.inicio[0] + u[0] * x, parede.inicio[1] + u[1] * x, z)

        nome, meio = f"vidro-{janela.id}", z0 + alto / 2
        if janela.abertura == "basculante":
            vao = alto / 3
            for i in range(3):
                z = z0 + (i + 0.5) * vao
                # a borda de cima entra e a de baixo sai: a chuva escorre para fora
                with self.agindo(acao, "Basculante", Movimento(em(d0, z), eixo, -50.0 * s)):
                    self._no_vao(parede, d0 + larg / 2, 0, z, (larg - 4, 6, vao - 34),
                                 f"{nome}-{i}", vidro)  # fmt: skip
            return
        if janela.abertura == "maxim_ar":
            with self.agindo(acao, rotulo, Movimento(em(d0, z0 + alto), eixo, -40.0 * s)):
                self._no_vao(parede, d0 + larg / 2, 0, meio, (larg - 4, 8, alto - 4), nome, vidro)
                self._no_vao(parede, d0 + larg / 2, 20, z0 + 25, (90, 20, 18),
                             f"caixilho-{janela.id}-px", metal, 6)  # fmt: skip
            return
        cada = larg / folhas
        correr = janela.abertura == "correr"
        for i in range(folhas):
            xa, xb = d0 + i * cada, d0 + (i + 1) * cada
            if correr:
                # quatro ou mais: as duas do meio se separam; senão, a última corre
                if folhas >= 4 and i in (folhas // 2 - 1, folhas // 2):
                    anda = -1 if i == folhas // 2 - 1 else 1
                else:
                    anda = -1 if folhas in (2, 3) and i == folhas - 1 else 0
                passo = anda * (cada - 30)
                mov = Movimento(vetor=(u[0] * passo, u[1] * passo, 0.0))
                fundo = 12.0 if anda else -12.0  # um trilho para cada: passam uma pela outra
            else:
                anda = 1 if i % 2 == 0 else -1
                mov = Movimento(em(xa if anda > 0 else xb, 0), angulo=-85.0 * s * anda)
                fundo = 0.0
            with self.agindo(acao, rotulo, mov) if anda else nullcontext():
                self._no_vao(parede, (xa + xb) / 2, fundo, meio, (cada - 8, 6, alto - 2),
                             f"{nome}-{i}", vidro)  # fmt: skip
                cx = f"caixilho-{janela.id}"
                for k, x in (("m", xa + 12), ("n", xb - 12)):
                    self._no_vao(parede, x, fundo, meio, (24, 20, alto), f"{cx}-{k}{i}", mat)
                if anda:  # puxador na borda que se solta
                    x = xb - 12 if (anda < 0) == correr else xa + 12
                    self._no_vao(parede, x, fundo + 16, meio, (12, 12, 110), f"{cx}-px{i}", metal,
                                 4)  # fmt: skip

    def veneziana(
        self, janela: Janela, parede: Any, d0: float, larg: float, pe: float, topo: float,
        e: float, f: float,
    ) -> None:  # fmt: skip
        """Folhas de veneziana por fora do vidro, com montantes e palhetas a cada 5 cm: na de
        correr cobrem metade do vão (a outra metade fica aberta, com o vidro à vista); na de
        abrir aparecem fechadas, cobrindo o vão todo."""
        mat = self.material("caixilho", CORES_PADRAO["caixilho"], rugosidade=0.35)
        fora = -(f / 2 + 12)  # do lado de fora do vidro (lado oposto a este cômodo)
        largura = larg / 2 if (janela.abertura or "correr") == "correr" else larg
        x0, x1 = d0 + e, d0 + e + largura - 2 * e
        meio, alto = (x0 + x1) / 2, topo - pe - 2 * e
        nome = f"veneziana-{janela.id}"
        for k, x in (("e", x0 + 20), ("d", x1 - 20)):
            self._no_vao(parede, x, fora, pe + e + alto / 2, (40, 24, alto), f"{nome}-{k}", mat)
        z, i = pe + e + 30, 0
        while z < topo - e - 30:
            self._no_vao(parede, meio, fora, z, (x1 - x0 - 80, 18, 32), f"{nome}-p{i}", mat, 2)
            z += 50.0
            i += 1

    def batente(self, porta: Porta, parede: Any) -> None:
        """Batente (dois montantes e a travessa) em volta do vão da porta."""
        mat = self.material("porta", CORES_PADRAO["porta"], rugosidade=0.5)
        d0, larg, alt = porta.distancia_inicio.valor, porta.largura.valor, float(porta.altura.valor)
        fundo, e = parede.espessura.valor + 20, 40.0
        # vão até o teto: a travessa encostada nele dividia o plano com o topo de um forro
        # (listras na vista de cima)
        alt = min(alt, self.pe - 2)
        # dentro do vão: invadir a parede/verga deixa faces no mesmo plano (saem pretas)
        for lado, x in (("e", d0 + e / 2), ("d", d0 + larg - e / 2)):
            self._no_vao(
                parede,
                x,
                0,
                (alt - e) / 2,
                (e, fundo, alt - e),
                f"batente-{porta.id}-{lado}",
                mat,
                4,
            )
        self._no_vao(
            parede,
            d0 + larg / 2,
            0,
            alt - e / 2,
            (larg, fundo, e),
            f"batente-{porta.id}-t",
            mat,
            4,
        )

    def luminarias(self) -> None:
        """Plafonier acesa em cada ponto de luz do teto deste cômodo."""
        mat = self.material("luminaria", CORES_PADRAO["luminaria"], emissao=4.0)
        for i in self.pav.instalacoes:
            no_teto = isinstance(i, PontoInstalacao) and i.tipo == "ponto_luz"
            if no_teto and self.util.contains(Point(i.posicao)):  # type: ignore[union-attr]
                x, y = i.posicao
                teto = self._teto_em(Point(x, y))
                tamanho = (380.0, 380.0, 70.0)
                oculto = ["superior", "perspectiva"] if self.no_pavimento else ["superior"]
                with self.agindo(
                    f"luz/{i.id}", "Luz do teto", tipo="luz", aberta=True,
                    pontos=((x, y, teto - 120.0),), cor="#FFE9CC",
                ):  # fmt: skip
                    self.caixa(f"luminaria-{i.id}", (x, y, teto - 35), tamanho, 0.0, mat, 30,
                               oculto)  # fmt: skip

    def chuveiros(self) -> None:
        """Chuveiro em cada box: no ponto de água alto da parede dele (a das costas ou uma das
        laterais) ou, sem ponto, no meio das costas do box. Braço, crivo e registro; no visor, a
        água liga e desliga."""
        metal = self.material("metal", CORES_PADRAO["metal"], rugosidade=0.3, metal=True)
        for m in self.moveis:
            item = catalogo.item_do_tipo(m.tipo)
            if item is None or item.simbolo is not Simbolo.BOX:
                continue
            area = geometria.poligono_movel(m).buffer(150)
            ponto = next(
                (i for i in self.pav.instalacoes
                 if isinstance(i, PontoInstalacao) and i.tipo in ("agua_fria", "agua_quente")
                 and i.altura.valor >= 1700 and area.contains(Point(i.posicao))),
                None,
            )  # fmt: skip
            z = float(ponto.altura.valor) if ponto else 2100.0
            z = min(z, self.pe - 60)
            # lados do box com parede: meio do lado e o sentido para dentro
            f = geometria.frente_movel(m)
            mx, my = m.largura.valor / 2, m.profundidade.valor / 2
            lados = [
                (geometria.girar_movel(m, 0, -my), f),
                (geometria.girar_movel(m, -mx, 0), (f[1], -f[0])),
                (geometria.girar_movel(m, mx, 0), (-f[1], f[0])),
            ]
            (fx, fy), frente = lados[0]
            if ponto:  # a saída fica na face da parede mais perto, na direção do ponto
                px, py = ponto.posicao
                (fx, fy), frente = min(
                    lados, key=lambda s: abs((px - s[0][0]) * s[1][0] + (py - s[0][1]) * s[1][1])
                )
                ao_longo = (px - fx) * -frente[1] + (py - fy) * frente[0]
                fx, fy = fx - frente[1] * ao_longo, fy + frente[0] * ao_longo
            saida = 330.0
            bx, by = fx + frente[0] * saida, fy + frente[1] * saida
            ang = math.degrees(math.atan2(frente[1], frente[0]))
            nome = f"chuveiro-{m.id}"
            with self.agindo(
                f"agua/{m.id}", "Chuveiro", tipo="agua", pontos=((bx, by, z - 62),),
                ate=10.0, raio=85.0,
            ):  # fmt: skip
                meio = ((fx + bx) / 2, (fy + by) / 2, z)
                self.caixa(self._n(f"{nome}-braco"), meio, (saida, 22, 22), ang, metal, 10)
                crivo = enfeites3d.tornear(
                    (bx, by, z - 60), [(0, 0), (100, 0), (104, 8), (40, 34), (14, 62), (0, 62)]
                )
                self.malha(self._n(f"{nome}-crivo"), *crivo, metal, suave=True)
                rx, ry = fx + frente[0] * 18, fy + frente[1] * 18
                registro = enfeites3d.tornear(
                    (rx - frente[0] * 18, ry - frente[1] * 18, 1100.0),
                    [(0, 0), (42, 0), (42, 8), (24, 12), (22, 48), (0, 50)],
                    (float(frente[0]), float(frente[1]), 0.0),
                )
                self.malha(self._n(f"{nome}-registro"), *registro, metal, suave=True)

    def porta(self, porta: Porta, parede: Any) -> None:
        """Folha aberta a 90° para dentro do cômodo (portas que abrem para fora não aparecem).
        Camarão: as duas folhas dobradas em "V" junto da dobradiça. Pivotante: a folha a 90°
        no eixo, atravessando a parede. Embutida e de correr: a folha fica fora de vista. De
        correr que abre no meio: as duas folhas fechadas, por cima da parede."""
        if porta.folha == "correr_central":
            if porta.id not in self.portas_feitas:
                self.portas_feitas.add(porta.id)
                self.porta_correr_central(porta, parede)
            return
        if porta.folha not in ("giro", "camarao", "pivotante") or porta.abre_para != self.comodo.id:
            return
        if porta.folha == "camarao":
            self.porta_camarao(porta, parede)
            return
        if porta.folha == "pivotante":
            self.porta_pivotante(porta, parede)
            return
        giro = geometria.giro_porta(self.pav, porta)
        if giro is None:
            return
        _, n = geometria.direcao(parede)
        s = 1 if porta.abre_para == parede.lado_a else -1
        centro, *arco = list(giro.exterior.coords)[:-1]
        # ponta da folha aberta: o ponto do arco na direção da normal (para dentro)
        ponta = max(
            arco, key=lambda p: (p[0] - centro[0]) * n[0] * s + (p[1] - centro[1]) * n[1] * s
        )
        mx, my = (centro[0] + ponta[0]) / 2, (centro[1] + ponta[1]) / 2
        ang = math.degrees(math.atan2(ponta[1] - centro[1], ponta[0] - centro[0]))
        larg, alt = porta.largura.valor, porta.altura.valor
        mat = self.material("porta", CORES_PADRAO["porta"], rugosidade=0.5)
        # aberta no desenho; fecha até o outro lado do arco, rente à parede
        fechada = min(
            arco, key=lambda p: (p[0] - centro[0]) * n[0] * s + (p[1] - centro[1]) * n[1] * s
        )
        giro_ = math.degrees(math.atan2(fechada[1] - centro[1], fechada[0] - centro[0])) - ang
        fecha = Movimento((*centro, 0.0), angulo=(giro_ + 180) % 360 - 180)
        acao = (f"abertura/{porta.id}", "Porta")
        with self.agindo(*acao, fecha, aberta=True):
            self.folha_porta(porta, (mx, my), ang, larg, float(alt), mat)
            self._macaneta(porta, centro, ponta, ang, larg)

    def _macaneta(
        self, porta: Porta, centro: tuple[float, float], ponta: tuple[float, float], ang: float,
        larg: float,
    ) -> None:  # fmt: skip
        # maçaneta perto da ponta da folha, dos dois lados
        metal = self.material("metal", CORES_PADRAO["metal"], rugosidade=0.3, metal=True)
        vx, vy = (ponta[0] - centro[0]) / larg, (ponta[1] - centro[1]) / larg
        hx, hy = centro[0] + vx * (larg - 70), centro[1] + vy * (larg - 70)
        for lado in (1, -1):
            px, py = hx - vy * 32 * lado, hy + vx * 32 * lado
            self.caixa(f"macaneta-{porta.id}-{lado}", (px, py, 1050), (120, 25, 22), ang, metal, 8)

    def porta_correr_central(self, porta: Porta, parede: Any) -> None:
        """Duas folhas fechadas, encontrando-se no meio do vão, a 2,5 cm da face da parede do
        lado de ``abre_para`` (sem ele, do ``de``); trilho em cima, por toda a corrida delas
        (o vão e meia largura para cada lado), e puxadores no encontro."""
        lado = porta.abre_para or porta.de
        s_parede = 1 if parede.lado_a == self.comodo.id else -1
        s_lado = 1 if parede.lado_a == lado else -1
        # ``_no_vao`` mede para o lado deste cômodo; a folha fica do lado ``lado``
        dentro = s_parede * s_lado * (parede.espessura.valor / 2 + 25)
        d0, larg = float(porta.distancia_inicio.valor), float(porta.largura.valor)
        alt = float(porta.altura.valor)
        folha = larg / 2 + 20  # cobre 2 cm do batente de cada lado
        mat = self.material("porta", CORES_PADRAO["porta"], rugosidade=0.5)
        u, n = geometria.direcao(parede)
        ang = math.degrees(math.atan2(u[1], u[0]))
        alu = self.material("aluminio", CORES_PADRAO["aluminio"], rugosidade=0.3, metal=True)
        metal = self.material("metal", CORES_PADRAO["metal"], rugosidade=0.3, metal=True)
        for i, x in enumerate((d0 - 20 + folha / 2, d0 + larg + 20 - folha / 2)):
            px = parede.inicio[0] + u[0] * x + n[0] * s_parede * dentro
            py = parede.inicio[1] + u[1] * x + n[1] * s_parede * dentro
            corrida = (larg / 2 - 60) * (-1 if i == 0 else 1)  # o puxador fica no vão
            abre = Movimento(vetor=(u[0] * corrida, u[1] * corrida, 0.0))
            with self.agindo(f"abertura/{porta.id}", "Porta de correr", abre):
                self.folha_porta(porta, (px, py), ang, folha, alt, mat, f"porta-{porta.id}-{i}")
                # puxador vertical perto do encontro das folhas, dos dois lados do vidro
                borda = x + (folha / 2 - 70) * (1 if i == 0 else -1)
                for k in (1, -1):
                    self._no_vao(
                        parede, borda, dentro + k * 30, 1050, (25, 25, 600),
                        f"puxador-{porta.id}-{i}-{k}", metal, 8,
                    )  # fmt: skip
        self._no_vao(
            parede, d0 + larg / 2, dentro, alt + 35, (2 * larg + 40, 60, 70),
            f"trilho-{porta.id}", alu, 4,
        )  # fmt: skip

    def folha_porta(
        self, porta: Porta, meio: tuple[float, float], ang: float, larg: float, alt: float,
        mat: str, nome: str | None = None,
    ) -> None:  # fmt: skip
        """Uma folha de porta (centro ``meio`` na planta, girada ``ang``) com o estilo dela:
        lisa, almofadada (almofadas salientes nas duas faces), vidro (visor no alto) ou
        veneziana (palhetas na metade de baixo)."""
        nome = nome or f"porta-{porta.id}"
        estilo = porta.estilo or "lisa"
        mx, my = meio
        r = math.radians(ang)
        ux, uy = math.cos(r), math.sin(r)

        def em(ao_longo: float) -> tuple[float, float]:
            return mx + ux * ao_longo, my + uy * ao_longo

        if estilo == "temperado":  # toda de vidro, sem caixilho
            vidro = self.material("vidro", CORES_PADRAO["vidro"], vidro=True)
            self.caixa(nome, (mx, my, alt / 2 + 5), (larg, 10, alt - 10), ang, vidro)
            return
        if estilo != "vidro":
            self.caixa(nome, (mx, my, alt / 2), (larg, 35, alt), ang, mat, 3)
        m = min(120.0, larg * 0.15)
        if estilo == "almofadada":
            meio_z = alt * 0.48
            for i, (z0, z1) in enumerate(
                ((m * 1.5, meio_z - m / 2), (meio_z + m / 2, alt - m * 1.5))
            ):
                self.caixa(
                    f"{nome}-almofada{i}",
                    (mx, my, (z0 + z1) / 2),
                    (larg - 2 * m, 43, z1 - z0),
                    ang,
                    mat,
                    6,
                )
        elif estilo == "vidro":
            vidro = self.material("vidro", CORES_PADRAO["vidro"], vidro=True)
            z_vidro = alt * 0.45
            self.caixa(nome, (mx, my, z_vidro / 2), (larg, 35, z_vidro), ang, mat, 3)
            topo = alt - m * 1.5
            self.caixa(
                f"{nome}-travessa", (mx, my, (topo + alt) / 2), (larg, 35, alt - topo), ang, mat, 3
            )
            for lado in (-1, 1):
                cx, cy = em(lado * (larg - m) / 2)
                self.caixa(
                    f"{nome}-montante{lado}",
                    (cx, cy, (z_vidro + topo) / 2),
                    (m, 35, topo - z_vidro),
                    ang,
                    mat,
                    3,
                )
            self.caixa(
                f"{nome}-vidro",
                (mx, my, (z_vidro + topo) / 2),
                (larg - 2 * m, 10, topo - z_vidro),
                ang,
                vidro,
            )
        elif estilo == "veneziana":
            z = m * 1.5
            i = 0
            while z < alt * 0.45:
                self.caixa(f"{nome}-palheta{i}", (mx, my, z), (larg - 2 * m, 41, 18), ang, mat, 2)
                z += 60.0
                i += 1

    def porta_pivotante(self, porta: Porta, parede: Any) -> None:
        """A folha aberta a 90° no eixo (no meio da parede, a ``pivo`` da dobradiça): a parte
        maior para o lado ``abre_para``, a menor para o outro."""
        u, n = geometria.direcao(parede)
        s = 1 if porta.abre_para == parede.lado_a else -1
        larg, d0 = porta.largura.valor, porta.distancia_inicio.valor
        p = geometria.pivo_da_porta(porta)
        t = d0 + p if porta.dobradica != "fim" else d0 + larg - p  # eixo ao longo da parede
        ex, ey = parede.inicio[0] + u[0] * t, parede.inicio[1] + u[1] * t
        w = (n[0] * s, n[1] * s)
        meio = (ex + w[0] * (larg - 2 * p) / 2, ey + w[1] * (larg - 2 * p) / 2)
        ang = math.degrees(math.atan2(w[1], w[0]))
        mat = self.material("porta", CORES_PADRAO["porta"], rugosidade=0.5)
        metal = self.material("metal", CORES_PADRAO["metal"], rugosidade=0.3, metal=True)
        ao_fim = 1 if porta.dobradica != "fim" else -1  # para onde a parte maior fecha
        v = (u[0] * ao_fim, u[1] * ao_fim)
        fecha = Movimento((ex, ey, 0.0), angulo=90.0 if w[0] * v[1] - w[1] * v[0] > 0 else -90.0)
        with self.agindo(f"abertura/{porta.id}", "Porta", fecha, aberta=True):
            self.folha_porta(porta, meio, ang, larg, float(porta.altura.valor), mat)
            # puxador vertical comprido perto da ponta maior, dos dois lados da folha
            px, py = ex + w[0] * (larg - p - 90), ey + w[1] * (larg - p - 90)
            for lado in (1, -1):
                qx, qy = px - w[1] * 32 * lado, py + w[0] * 32 * lado
                self.caixa(f"puxador-{porta.id}-{lado}", (qx, qy, 1050), (25, 25, 900), ang,
                           metal, 8)  # fmt: skip

    def guarnicao(self, ab: Porta | Janela, parede: Any, base: float, topo: float) -> None:
        """Guarnição (moldura) nas duas faces da parede, em volta do vão: as laterais e a de
        cima (na janela, também embaixo pelo lado de fora; por dentro há o peitoril)."""
        if ab.guarnicao is None:
            return
        # sai 20 mm da parede: o rodapé sai menos, e as frentes não ficam no mesmo plano
        g, sai = float(ab.guarnicao.valor), 20.0
        mat = self.material("porta", CORES_PADRAO["porta"], rugosidade=0.5)
        d0, larg = ab.distancia_inicio.valor, ab.largura.valor
        face = parede.espessura.valor / 2 + sai / 2
        alto = topo - base
        for lado in (1, -1):
            fundo = lado * face
            nome = f"guarnicao-{ab.id}-{'d' if lado > 0 else 'f'}"
            for k, x in (("e", d0 - g / 2), ("d", d0 + larg + g / 2)):
                self._no_vao(parede, x, fundo, base + (alto + g) / 2, (g, sai, alto + g),
                             f"{nome}{k}", mat, 2)  # fmt: skip
            self._no_vao(parede, d0 + larg / 2, fundo, topo + g / 2, (larg, sai, g),
                         f"{nome}t", mat, 2)  # fmt: skip
            if isinstance(ab, Janela) and lado < 0:
                self._no_vao(parede, d0 + larg / 2, fundo, base - g / 2, (larg + 2 * g, sai, g),
                             f"{nome}b", mat, 2)  # fmt: skip

    def porta_camarao(self, porta: Porta, parede: Any) -> None:
        """Duas folhas de meia largura dobradas em "V" (60°) junto da dobradiça."""
        u, n = geometria.direcao(parede)
        s = 1 if porta.abre_para == parede.lado_a else -1
        d0, larg, alt = porta.distancia_inicio.valor, porta.largura.valor, float(porta.altura.valor)
        meia = parede.espessura.valor / 2
        ini = (parede.inicio[0] + u[0] * d0, parede.inicio[1] + u[1] * d0)
        fim = (ini[0] + u[0] * larg, ini[1] + u[1] * larg)
        dobradica, outro = (ini, fim) if porta.dobradica != "fim" else (fim, ini)
        v = ((outro[0] - dobradica[0]) / larg, (outro[1] - dobradica[1]) / larg)
        w = (n[0] * s, n[1] * s)
        p0 = (dobradica[0] + w[0] * meia, dobradica[1] + w[1] * meia)
        f = larg / 2
        p1 = (p0[0] + v[0] * f * 0.5 + w[0] * f * 0.866, p0[1] + v[1] * f * 0.5 + w[1] * f * 0.866)
        p2 = (p0[0] + v[0] * f, p0[1] + v[1] * f)
        mat = self.material("porta", CORES_PADRAO["porta"], rugosidade=0.5)
        for i, (a, b) in enumerate(((p0, p1), (p1, p2))):
            ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
            meio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            # fechada: as duas em linha, rentes à face da parede
            alvo = (p0[0] + v[0] * f * (i + 0.5), p0[1] + v[1] * f * (i + 0.5))
            giro = (math.degrees(math.atan2(v[1], v[0])) - ang + 180) % 360 - 180
            fecha = Movimento(
                (*meio, 0.0), angulo=giro, vetor=(alvo[0] - meio[0], alvo[1] - meio[1], 0.0)
            )
            with self.agindo(f"abertura/{porta.id}", "Porta camarão", fecha, aberta=True):
                self.folha_porta(porta, meio, ang, f - 6, alt, mat, f"porta-{porta.id}-{i}")

    def rodape(self) -> None:
        if not self.pav.rodape:
            return
        h = float(self.pav.rodape.valor)
        mat = self.material("rodape", self.cores["rodape"])
        faixa = self.util.difference(self.util.buffer(-12, join_style="mitre"))
        # sem rodapé atravessando as portas
        portas = []
        for ab in self.pav.aberturas:
            parede = self.pav.parede(ab.parede)
            if isinstance(ab, Porta) and parede is not None and ab.parede in self.comodo.paredes:
                u, _ = geometria.direcao(parede)
                d0 = ab.distancia_inicio.valor
                a = (parede.inicio[0] + u[0] * d0, parede.inicio[1] + u[1] * d0)
                b = (a[0] + u[0] * ab.largura.valor, a[1] + u[1] * ab.largura.valor)
                portas.append(LineString([a, b]).buffer(parede.espessura.valor, cap_style="flat"))
        if portas:
            faixa = faixa.difference(unary_union(portas))
        for f in revestimentos.faces(self.pav, self.comodo):  # a cerâmica que desce até o piso
            if f.revestimento.de is None or f.revestimento.de.valor < h:
                linha = LineString([f.p, f.q]).buffer(13, cap_style="square")
                faixa = faixa.difference(linha)
        for i, pol in enumerate(_poligonos(faixa)):
            self.prisma(self._n(f"rodape-{i}"), pol, 0, h, mat)

    # -- móveis

    def moveis_(self) -> None:
        for m in self.moveis:
            mat = self.material_movel(m)
            if m.forma is not None and _forma_em_bloco(m):
                self.movel_com_forma(m, mat)
                continue
            pecas, acoes = self.montar_movel(m, mat)
            raiz = f"{self.comodo.id}/{m.id}/"

            def ponto(p: Vetor, m: Movel = m) -> Vetor:
                return (*geometria.girar_movel(m, p[0], p[1]), p[2])

            def vetor(v: Vetor, m: Movel = m) -> Vetor:
                cos, sen = _COS_SEN[m.rotacao]
                return (v[0] * cos - v[1] * sen, v[0] * sen + v[1] * cos, v[2])

            for a in acoes:
                nova = a.levar(raiz + a.id, ponto, vetor)
                self.acoes.append(replace(nova, extras={"movel": m.id}).json())
            # forro rebaixado: some com o teto na vista de cima, senão tampa o que está embaixo
            rebaixado = m.tipo == "forro_spots"
            for peca in pecas:
                if rebaixado:
                    peca = replace(peca, extras={**peca.extras, "rebaixado": "1"})
                if "acao" in peca.extras:
                    peca = replace(peca, extras={**peca.extras, "acao": raiz + peca.extras["acao"]})
                if peca.malha is not None:
                    verts, faces = peca.malha
                    self.malha(
                        self._n(f"{m.id}-{peca.nome}"),
                        [(*geometria.girar_movel(m, x, y), z) for x, y, z in verts],
                        faces,
                        peca.material,
                        suave=True,
                        extras={"movel": m.id, "parte": CORPO, **peca.extras},
                    )
                    continue
                x0, y0, z0, x1, y1, z1 = peca.caixa
                cx, cy = geometria.girar_movel(m, (x0 + x1) / 2, (y0 + y1) / 2)
                parte = parte_da_peca(peca.nome)
                self.caixa(
                    self._n(f"{m.id}-{peca.nome}"),
                    (cx, cy, (z0 + z1) / 2),
                    (x1 - x0, y1 - y0, z1 - z0),
                    float(m.rotacao),
                    self.material_da_parte(m, parte, peca.material),
                    peca.chanfro,
                    self._oculto_teto if rebaixado else None,
                    extras={"movel": m.id, "parte": parte, **peca.extras},
                )

    def material_movel(self, m: Movel) -> str:
        """Material da caixa: o acabamento escolhido (textura, brilho e cor padrão) ou o
        padrão do tipo. A cor da variação vale por cima dos dois."""
        acab = ACABAMENTOS.get(m.acabamento) if m.acabamento else None
        if acab is None:
            textura: dict[str, Any] = {}
            if (m.tipo, m.modelo) in CORES_MODELO and m.tipo != "sofa":
                pass
            elif TEXTURA_MOVEL.get(m.tipo) == "madeira_lisa":
                textura = {"textura": "madeira", "tabuas": False}
            elif m.tipo in TEXTURA_MOVEL:
                textura = {"textura": TEXTURA_MOVEL[m.tipo]}
            return self.material(f"movel-{m.id}", self.cor_movel(m), rugosidade=0.55, **textura)
        pintada = self.cores_moveis.get(m.id) or self.cores_moveis.get(m.tipo)
        extra: dict[str, Any] = {}
        if acab.textura == "madeira":
            extra["textura"] = "madeira"
        elif acab.textura == "madeira_lisa":
            extra.update(textura="madeira", tabuas=False)
        if acab.metal:
            extra["metal"] = True
        return self.material(
            f"movel-{m.id}", pintada or acab.cor, rugosidade=acab.rugosidade, **extra
        )

    def movel_com_forma(self, m: Movel, mat: str) -> None:
        """Móvel arredondado, redondo ou em L: o corpo (ou o tampo, na mesa) é a forma
        extrudada; a mesa ganha pés distribuídos por dentro da forma."""
        base = float(m.elevacao.valor) if m.elevacao else 0.0
        topo = base + m.altura.valor
        forma = geometria.poligono_movel(m)
        item = catalogo.item_do_tipo(m.tipo)
        if item is None or item.simbolo is not Simbolo.MESA:
            self.prisma(self._n(f"{m.id}-corpo"), forma, base, topo, mat,
                        extras={"movel": m.id, "parte": CORPO})  # fmt: skip
            return
        tampo = self.material_da_parte(m, "tampo", mat)
        self.prisma(self._n(f"{m.id}-tampo"), forma, topo - 30, topo, tampo,
                    extras={"movel": m.id, "parte": "tampo"})  # fmt: skip
        pe = self.material_da_parte(m, "pes", mat)
        for i, (x, y) in enumerate(_pes_da_forma(m)):
            cx, cy = geometria.girar_movel(m, x, y)
            self.caixa(self._n(f"{m.id}-pe{i}"), (cx, cy, (base + topo - 30) / 2),
                       (50, 50, topo - 30 - base), float(m.rotacao), pe, 4,
                       extras={"movel": m.id, "parte": "pes"})  # fmt: skip

    def material_da_parte(self, m: Movel, parte: str, base: str) -> str:
        """Material da peça: o dela, ou uma cópia com a cor da parte na variação (o id do
        móvel vale mais que o tipo). Mantém textura e acabamento do original."""
        if parte == CORPO:
            return base
        cor = self.cores_pecas.get(m.id, {}).get(parte) or self.cores_pecas.get(m.tipo, {}).get(
            parte
        )
        if not cor:
            return base
        props = {k: v for k, v in self.materiais[base].items() if k != "cor"}
        # ``base@móvel@parte``: o visor 3D lê a base para voltar à cor dela
        return self.material(f"{base}@{m.id}@{parte}", cor, **props)

    def pecas_movel(self, m: Movel, mat: str) -> list[Peca]:
        return self.montar_movel(m, mat)[0]

    def montar_movel(self, m: Movel, mat: str) -> tuple[list[Peca], list[Acao]]:
        """Peças (e o que se mexe nelas) no referencial do móvel (costas em -y, frente em +y),
        com z a partir do piso.

        Cada tipo de símbolo do catálogo tem um "construtor" com as partes que fazem o
        móvel parecer de verdade (recuos, frestas, puxadores, almofadas, edredom); as
        quinas saem arredondadas pelo ``chanfro``.
        """
        item = catalogo.item_do_tipo(m.tipo)
        simbolo = item.simbolo if item else Simbolo.GENERICO
        f = _Feitio(self, m, mat)
        if m.construcao is not None:
            f.planejado()
        elif m.tipo == "nicho_iluminado":
            f.nicho_iluminado()
        elif m.tipo == "forro_spots":
            f.forro_spots()
        elif m.bancada is not None:
            f.bancada()
        elif simbolo is Simbolo.CAMA:
            f.cama()
        elif simbolo is Simbolo.ASSENTO and m.forma == "L" and m.tipo == "sofa":
            f.assento_l()
        elif sala_planejada.eh_sofa_cama(m):
            f.sofa_cama()
        elif simbolo is Simbolo.ASSENTO:
            f.assento()
        elif simbolo is Simbolo.CADEIRA:
            f.cadeira()
        elif simbolo is Simbolo.MESA:
            f.mesa()
        elif simbolo is Simbolo.TELA:
            f.tela()
        elif simbolo is Simbolo.PORTAS:
            f.portas()
        elif simbolo is Simbolo.GAVETAS:
            f.gavetas()
        elif simbolo is Simbolo.PRATELEIRAS:
            f.prateleiras()
        elif simbolo is Simbolo.PIA:
            f.pia()
        elif simbolo is Simbolo.FOGAO:
            f.fogao()
        elif simbolo is Simbolo.GELADEIRA:
            f.geladeira()
        elif simbolo is Simbolo.VASO:
            f.vaso()
        elif simbolo is Simbolo.BOX:
            f.box()
        elif simbolo is Simbolo.BELICHE:
            f.beliche()
        elif simbolo is Simbolo.CADEIRA_GIRATORIA:
            f.cadeira_giratoria()
        elif simbolo is Simbolo.MAQUINA:
            f.maquina()
        elif simbolo is Simbolo.MONITOR:
            f.monitor()
        elif simbolo is Simbolo.NOTEBOOK:
            f.notebook()
        elif simbolo is Simbolo.GABINETE:
            f.gabinete()
        elif simbolo is Simbolo.TECLADO:
            f.teclado()
        elif simbolo is Simbolo.CHURRASQUEIRA:
            f.churrasqueira()
        elif simbolo is Simbolo.AR_CONDICIONADO:
            f.ar_condicionado()
        elif simbolo is Simbolo.VENTILADOR_TETO:
            f.ventilador_teto()
        elif simbolo is Simbolo.VENTILADOR:
            f.ventilador()
        elif simbolo is Simbolo.COIFA:
            f.coifa()
        elif simbolo is Simbolo.FORNO:
            f.forno()
        elif simbolo is Simbolo.RIPADO:
            f.ripado()
        elif simbolo is Simbolo.BALCAO:
            f.balcao()
        elif simbolo is Simbolo.CESTOS:
            f.cestos()
        elif simbolo is Simbolo.VARAO:
            f.varao()
        elif simbolo is Simbolo.QUADROS:
            f.quadros()
        elif simbolo is Simbolo.ENFEITE:
            enfeites3d.montar(f)
        else:
            f.p("corpo", -f.w, -f.d, f.base, f.w, f.d, f.topo, chanfro=10)
        return f.pecas, f.acoes

    # -- câmeras e luzes

    def _livre(self, folga: float) -> BaseGeometry:
        """Área onde dá para ficar em pé: longe de paredes, pilares, escadas, móveis no piso e
        giro de porta."""
        bloqueios = unary_union(
            [geometria.poligono_movel(m).buffer(folga) for m in self.moveis if m.ocupa_piso]
            + [
                g.buffer(folga)
                for e in self.pav.estrutura
                if isinstance(e, Pilar | Escada)
                and (g := geometria.poligono_estrutura(self.pav, e))
            ]
            + [
                g.buffer(folga)
                for ab in self.pav.aberturas
                if isinstance(ab, Porta) and (g := geometria.giro_porta(self.pav, ab)) is not None
            ]
            + [g.buffer(folga) for g in self.decoracao]
        )
        return self.util.buffer(-folga).difference(bloqueios)

    @property
    def _altos(self) -> BaseGeometry:
        """Planta do que tapa a foto: móveis no piso mais altos que a câmera e o giro das
        portas que abrem para dentro (guardada: a busca testa muitos pontos)."""
        if self._cache_altos is None:
            self._cache_altos = unary_union(
                [
                    geometria.poligono_movel(m)
                    for m in self.moveis
                    if m.ocupa_piso and m.altura.valor >= ALTURA_CAMERA
                ]
                # a folha aberta das portas que abrem para dentro (fica em algum ponto do giro)
                + [
                    g
                    for ab in self.pav.aberturas
                    if isinstance(ab, Porta)
                    and ab.abre_para == self.comodo.id
                    and (g := geometria.giro_porta(self.pav, ab)) is not None
                ]
            )
        return self._cache_altos

    @property
    def _baixos(self) -> BaseGeometry:
        """Planta dos móveis no piso de 30 cm até a altura da câmera (cama, sofá, mesa)."""
        if self._cache_baixos is None:
            self._cache_baixos = unary_union(
                [
                    geometria.poligono_movel(m)
                    for m in self.moveis
                    if m.ocupa_piso and 300 <= m.altura.valor < ALTURA_CAMERA
                ]
            )
        return self._cache_baixos

    def _visao_livre(
        self, pos: tuple[float, float], alvo: tuple[float, float], lente: float,
        baixos: bool = True,
    ) -> bool:  # fmt: skip
        """Nada tapando o quadro logo na frente da câmera: raios no ângulo de visão da lente;
        no máximo 1 de 11 bate num móvel alto (ou folha de porta) a menos de ``PERTO``, e
        no máximo metade num móvel baixo a menos de ``PERTO_BAIXO``."""
        altos = self._altos
        rasos = self._baixos if baixos else Polygon()
        meia = math.atan(SENSOR_MM / 2 / lente) * 0.9
        base = math.atan2(alvo[1] - pos[1], alvo[0] - pos[0])
        n = 11
        tapados = rentes = 0
        for i in range(n):
            a = base - meia + 2 * meia * i / (n - 1)
            dx, dy = math.cos(a), math.sin(a)
            if not altos.is_empty:
                tapados += LineString([pos, (pos[0] + dx * PERTO, pos[1] + dy * PERTO)]).intersects(
                    altos
                )
            if not rasos.is_empty:
                perto = (pos[0] + dx * PERTO_BAIXO, pos[1] + dy * PERTO_BAIXO)
                rentes += LineString([pos, perto]).intersects(rasos)
        return tapados <= 1 and rentes <= n // 2

    def _ponto_livre(
        self, desejado: tuple[float, float], alvo: tuple[float, float], lente: float = 17,
        baixos: bool = True,
    ) -> tuple[float, float] | None:  # fmt: skip
        """O ponto livre mais perto de ``desejado`` no caminho até ``alvo``, de onde a foto
        não sai tapada por um móvel alto (ou ``None``)."""
        for folga in (250.0, 150.0):
            livre = self._livre(folga)
            for k in range(0, 21):  # anda de ``desejado`` em direção ao alvo
                x = desejado[0] + (alvo[0] - desejado[0]) * k / 20
                y = desejado[1] + (alvo[1] - desejado[1]) * k / 20
                if math.dist((x, y), alvo) < 900:
                    break
                if livre.contains(Point(x, y)) and self._visao_livre((x, y), alvo, lente, baixos):
                    return (x, y)
        return None

    def _olhando(
        self,
        nome: str,
        titulo: str,
        pos: tuple[float, float],
        alvo: tuple[float, float],
        lente: float = 17,
        deslocamento: float = DESLOCAMENTO,
    ) -> dict[str, Any]:
        """Câmera nivelada (alvo na mesma altura): as paredes saem retas, como numa foto de
        imóvel; o deslocamento da lente põe mais piso no quadro sem inclinar a câmera."""
        return {
            "nome": nome,
            "titulo": titulo,
            "tipo": "perspectiva",
            "posicao": [round(pos[0], 1), round(pos[1], 1), ALTURA_CAMERA],
            "alvo": [round(alvo[0], 1), round(alvo[1], 1), ALTURA_CAMERA],
            "lente": lente,
            "deslocamento": deslocamento,
        }

    def cameras_disponiveis(self) -> dict[str, dict[str, Any]]:
        """Todas as vistas que fazem sentido neste cômodo, por nome.

        - ``perspectiva``: do ponto livre mais afastado do centro (grade de 100 mm);
        - ``porta``: de quem entra, logo depois da porta, olhando o cômodo;
        - ``cama``: em pé no pé da cama, olhando a cabeceira (se houver cama);
        - ``canto-N``: de cada canto livre, olhando o centro;
        - ``superior``: de cima, sem o teto.
        """
        c = self.util.centroid
        centro = (c.x, c.y)
        vistas: dict[str, dict[str, Any]] = {}

        pos = (c.x - 1.0, c.y - 1.0)
        for folga in (FOLGA_CAMERA, 250, 150):  # relaxa a folga em cômodo apertado
            livre = self._livre(folga)
            grade = _grade(self.util.bounds)
            longe = [g for g in grade if livre.contains(Point(g)) and math.dist(g, centro) >= 1500]
            longe.sort(key=lambda g: math.dist(g, centro), reverse=True)
            achado = next((g for g in longe if self._visao_livre(g, centro, 17)), None)
            if achado is None and longe:  # tudo tapado: fica o mais longe, como antes
                achado = longe[0]
            if achado is not None:
                pos = achado
                break
        vistas["perspectiva"] = self._olhando("perspectiva", "Perspectiva", pos, centro)

        for ab in self.pav.aberturas:
            parede = self.pav.parede(ab.parede)
            if not isinstance(ab, Porta) or parede is None or ab.parede not in self.comodo.paredes:
                continue
            u, n = geometria.direcao(parede)
            s = 1 if parede.lado_a == self.comodo.id else -1
            meio = ab.distancia_inicio.valor + ab.largura.valor / 2
            px = parede.inicio[0] + u[0] * meio + n[0] * s * 450
            py = parede.inicio[1] + u[1] * meio + n[1] * s * 450
            alvo = (c.x + (c.x - px) * 0.4, c.y + (c.y - py) * 0.4)
            # de quem entra; se um móvel alto tapa a foto, uns passos para dentro
            onde = (px, py) if self._visao_livre((px, py), alvo, 18) else None
            onde = onde or self._ponto_livre((px, py), alvo, lente=18)
            if onde is not None:
                vistas["porta"] = self._olhando("porta", "Da porta", onde, alvo, lente=18)
            break

        integrada = self._camera_do_vizinho(centro)
        if integrada is not None:
            vistas["integrada"] = integrada

        cama = next((m for m in self.moveis if m.tipo == "cama"), None)
        if cama is not None:
            fx, fy = geometria.frente_movel(cama)
            d = cama.profundidade.valor / 2
            pe = (cama.centro[0] + fx * (d + 1300), cama.centro[1] + fy * (d + 1300))
            cabeceira = (cama.centro[0] - fx * d, cama.centro[1] - fy * d)
            # a cama é o assunto: ela na frente não conta como foto tapada
            onde = self._ponto_livre(pe, cabeceira, lente=22, baixos=False)
            if onde is not None:
                vistas["cama"] = self._olhando("cama", "De frente para a cama", onde, cabeceira,
                                               lente=22, deslocamento=-0.18)  # fmt: skip

        anel = list(orient(_maior_poligono(self.util) or Polygon(), 1.0).exterior.coords)[:-1]
        n_canto = 0
        for x, y in anel:
            dx, dy = c.x - x, c.y - y
            dist = math.hypot(dx, dy) or 1.0
            desejado = (x + dx / dist * 450, y + dy / dist * 450)
            onde = self._ponto_livre(desejado, centro)
            if onde is None:
                continue
            n_canto += 1
            vistas[f"canto-{n_canto}"] = self._olhando(
                f"canto-{n_canto}", f"Canto {n_canto}", onde, centro
            )

        x0, y0, x1, y1 = self.util.bounds
        maior = max(x1 - x0, y1 - y0)
        vistas["superior"] = {
            "nome": "superior",
            "titulo": "De cima",
            "tipo": "ortografica",
            # mira um pouco acima do piso e com folga: as paredes do fundo (inteiras) sobem no
            # quadro; as da frente saem cortadas (``cortar_paredes_da_frente``)
            "posicao": [c.x - maior * 0.6, c.y - maior * 0.75, maior * 2.2 + self.pe * 0.15],
            "alvo": [c.x, c.y, self.pe * 0.15],
            "escala": maior * 1.85,
        }
        return vistas

    def _camera_do_vizinho(self, centro: tuple[float, float]) -> dict[str, Any] | None:
        """Ambiente integrado: do cômodo ao lado, olhando para este por um vão largo e sem
        folha. É o ponto livre de lá mais longe e mais de lado (na diagonal aparecem duas
        paredes), com a linha até o centro passando no vão."""
        for ab in self.pav.aberturas:
            if not isinstance(ab, Porta) or ab.folha != "correr" or ab.largura.valor < VAO_LARGO:
                continue
            if ab.parede not in self.comodo.paredes:
                continue
            outro = self.pav.comodo(ab.para if ab.de == self.comodo.id else ab.de)
            parede = self.pav.parede(ab.parede)
            if outro is None or parede is None:
                continue
            try:
                viz = _Cena(self.carregado, self.pav, outro, None, no_pavimento=True)
            except ValueError:  # o vizinho não fecha
                continue
            u, _ = geometria.direcao(parede)
            t0, t1 = ab.distancia_inicio.valor, ab.distancia_inicio.valor + ab.largura.valor
            x0, y0 = parede.inicio
            vao = LineString([(x0 + u[0] * t, y0 + u[1] * t) for t in (t0, t1)])
            livre = viz._livre(FOLGA_CAMERA)
            grade = _grade(viz.util.bounds)
            grade = [g for g in grade if 2500 <= math.dist(g, centro) <= DISTANCIA_INTEGRADA]

            def nota(g: tuple[float, float], u: tuple[float, float] = u) -> float:
                """Longe, de lado e do lado para onde os móveis estão virados (senão a foto
                pega as costas da torre)."""
                de_lado = abs((g[0] - centro[0]) * u[0] + (g[1] - centro[1]) * u[1])
                frentes = 0.0
                for m in self.moveis:
                    fx, fy = geometria.frente_movel(m)
                    dx, dy = g[0] - m.centro[0], g[1] - m.centro[1]
                    frentes += max(0.0, (dx * fx + dy * fy) / (math.hypot(dx, dy) or 1.0))
                return math.dist(g, centro) + de_lado + 500 * frentes

            grade.sort(key=nota, reverse=True)
            for g in grade:
                passa = LineString([g, centro]).intersects(vao) and livre.contains(Point(g))
                if passa and viz._visao_livre(g, centro, 22, baixos=False):
                    camera = self._olhando(
                        "integrada", f"Do cômodo ao lado ({outro.nome})", g, centro, lente=22
                    )
                    camera["posicao"][2] = camera["alvo"][2] = ALTURA_INTEGRADA
                    return camera
        return None

    def cameras(
        self, vistas: tuple[str, ...] = ("perspectiva", "superior")
    ) -> list[dict[str, Any]]:
        if not vistas:  # cena para a tela (3D ao vivo): sem câmeras, sem a busca de ponto livre
            return []
        disponiveis = self.cameras_disponiveis()
        fora = [v for v in vistas if v not in disponiveis]
        if fora:
            raise KeyError(
                f"vista(s) {', '.join(fora)} não existem neste cômodo ({', '.join(disponiveis)})"
            )
        return [disponiveis[v] for v in vistas]

    def luzes(self) -> list[dict[str, Any]]:
        c = self.util.centroid
        x0, y0, x1, y1 = self.util.bounds
        area_m2 = self.util.area / 1e6
        return [
            {
                "tipo": "area",
                "posicao": [c.x, c.y, revestimentos.altura_forro(self.pav, self.comodo) - 30],
                "tamanho": [(x1 - x0) * LUZ_FRACAO, (y1 - y0) * LUZ_FRACAO],
                # luz de teto menor que o cômodo: as paredes escurecem para os cantos e os
                # móveis ganham volume (a do tamanho do cômodo deixava tudo chapado)
                "energia": LUZ_W_M2 * area_m2,
            },
            {"tipo": "sol", "direcao": self.direcao_sol(), "energia": SOL_W_M2, "abertura": 2.0},
            CEU,
        ]

    def direcao_sol(self) -> list[float]:
        """Sol entrando pela (primeira) janela do cômodo, a ~35° de altura; sem janela,
        uma direção fixa."""
        for ab in self.pav.vaos():
            parede = self.pav.parede(ab.parede)
            if isinstance(ab, Janela) and parede is not None and ab.parede in self.comodo.paredes:
                _, n = geometria.direcao(parede)
                s = 1 if parede.lado_a == self.comodo.id else -1
                ex, ey = n[0] * s, n[1] * s  # para dentro do cômodo
                giro = math.radians(25)  # um pouco de lado: a luz desenha a janela no piso
                dx = ex * math.cos(giro) - ey * math.sin(giro)
                dy = ex * math.sin(giro) + ey * math.cos(giro)
                alt = math.radians(35)
                return [
                    round(dx * math.cos(alt), 3),
                    round(dy * math.cos(alt), 3),
                    round(-math.sin(alt), 3),
                ]
        return [0.45, 0.35, -0.82]


def _forma_em_bloco(m: Movel) -> bool:
    """Móvel cuja forma sai como bloco extrudado (genérico, mesa); o sofá em L é montado
    peça a peça (:meth:`_Feitio.assento_l`)."""
    return m.tipo != "sofa" and m.bancada is None and len(geometria.formas_possiveis(m)) > 1


def _pes_da_forma(m: Movel) -> list[tuple[float, float]]:
    """Onde vão os pés de uma mesa com forma (referencial do móvel): redonda, nos quatro
    "cantos" da elipse; arredondada e em L, nos cantos da forma recuados para dentro."""
    w, d = m.largura.valor / 2, m.profundidade.valor / 2
    if m.forma == "redondo":
        return [(0.62 * w * math.cos(a), 0.62 * d * math.sin(a))
                for a in (math.pi / 4 * k for k in (1, 3, 5, 7))]  # fmt: skip
    recuo = 70.0
    if m.forma == "arredondado":
        r = min(float(m.raio.valor) if m.raio else geometria.RAIO_PADRAO, w, d)
        recuo = max(recuo, r * 0.6 + 40)
        return [(sx * (w - recuo), sy * (d - recuo)) for sx in (-1, 1) for sy in (-1, 1)]
    dentro = geometria.contorno_local(m).buffer(-recuo, join_style="mitre")
    if dentro.is_empty or not isinstance(dentro, Polygon):
        return [(0.0, 0.0)]
    return [(float(x), float(y)) for x, y in list(dentro.exterior.coords)[:-1]]


def _divide(a: float, b: float, folga: float = 20.0) -> list[tuple[float, float]]:
    """Trecho [a, b] em 1 a 3 almofadas iguais (como no sofá reto), com ``folga`` entre elas."""
    livre = b - a
    n = 1 if livre < 1100 else 2 if livre < 1900 else 3
    larg = (livre - folga * (n - 1)) / n
    return [(a + i * (larg + folga), a + i * (larg + folga) + larg) for i in range(n)]


_COS_SEN = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}


@dataclass(frozen=True)
class Peca:
    nome: str
    caixa: tuple[float, float, float, float, float, float]
    """x0, y0, z0, x1, y1, z1 no referencial do móvel."""
    material: str
    chanfro: float = 0.0
    extras: dict[str, str] = field(default_factory=dict)
    """Vão para os ``extras`` da peça na cena (ex.: ``da_porta`` no puxador da porta)."""
    malha: enfeites3d.Malha | None = None
    """Peça curva (vértices no referencial do móvel e faces); a ``caixa`` é a envoltória."""


class _Feitio:
    """Monta as peças de um móvel (medidas em mm; frente em +y)."""

    RODAPE = 80.0
    FRESTA = 3.0

    def __init__(self, cena: _Cena, m: Movel, mat: str) -> None:
        self.cena, self.m, self.mat = cena, m, mat
        self.w, self.d = m.largura.valor / 2, m.profundidade.valor / 2
        self.base = float(m.elevacao.valor) if m.elevacao else 0.0
        self.h = float(m.altura.valor)
        self.topo = self.base + self.h
        self.pecas: list[Peca] = []
        self.acoes: list[Acao] = []
        self._extras: dict[str, str] = {}

    @contextmanager
    def agindo(
        self, id_: str, rotulo: str, *movimentos: Movimento, tipo: Tipo = "abrir", **dados: Any
    ) -> Iterator[None]:
        """As peças criadas no bloco fazem parte da ação (mesma ideia de ``_Cena.agindo``)."""
        k = next((i for i, a in enumerate(self.acoes) if a.id == id_), None)
        n = 0
        if k is None:
            self.acoes.append(Acao(id_, rotulo, tipo, movimentos=movimentos, **dados))
        else:
            n = len(self.acoes[k].movimentos)
            todos = (*self.acoes[k].movimentos, *movimentos)
            self.acoes[k] = replace(self.acoes[k], movimentos=todos)
        n = n if movimentos else max(0, n - 1)  # sem movimento novo: segue o último
        antes, self._extras = self._extras, {"acao": id_, "mov": str(n)}
        try:
            yield
        finally:
            self._extras = antes

    def oco(
        self, nome: str, x0: float, y0: float, z0: float, x1: float, y1: float, z1: float,
        material: str | None = None, e: float = 18.0, frente: int = 1, dentro: str | None = None,
    ) -> None:  # fmt: skip
        """Caixa aberta na frente (+y, ou -y com ``frente=-1``), no lugar de um bloco cheio:
        com a porta aberta aparece o interior. ``dentro``: forro de outro material."""
        fundo = (y0, y0 + e) if frente > 0 else (y1 - e, y1)
        self.p(nome, x0, fundo[0], z0, x1, fundo[1], z1, material)
        ya, yb = (y0 + e, y1) if frente > 0 else (y0, y1 - e)
        self.p(f"{nome}-le", x0, ya, z0, x0 + e, yb, z1, material)
        self.p(f"{nome}-ld", x1 - e, ya, z0, x1, yb, z1, material)
        self.p(f"{nome}-lb", x0 + e, ya, z0, x1 - e, yb, z0 + e, material)
        self.p(f"{nome}-lt", x0 + e, ya, z1 - e, x1 - e, yb, z1, material)
        if dentro is None:
            return
        f, a, b = 2.0, x0 + e, x1 - e
        self.p(f"{nome}-ff", a, ya if frente > 0 else yb - f, z0 + e, b,
               ya + f if frente > 0 else yb, z1 - e, dentro)  # fmt: skip
        self.p(f"{nome}-fe", a, ya + f, z0 + e, a + f, yb - 1, z1 - e, dentro)
        self.p(f"{nome}-fd", b - f, ya + f, z0 + e, b, yb - 1, z1 - e, dentro)
        self.p(f"{nome}-fb", a + f, ya + f, z0 + e, b - f, yb - 1, z0 + e + f, dentro)
        self.p(f"{nome}-ft", a + f, ya + f, z1 - e - f, b - f, yb - 1, z1 - e, dentro)

    @property
    def interior(self) -> str:
        return self.cena.material("interior", "#EFEAE1", rugosidade=0.6)

    def caixa_gaveta(
        self, nome: str, x0: float, x1: float, z0: float, z1: float, y0: float, y1: float
    ) -> None:
        """A gaveta atrás da frente: fundo, laterais e costas (só aparece quando abre)."""
        e, mat = 12.0, self.interior
        xa, xb, za, zb = x0 + 16, x1 - 16, z0 + 14, z0 + 14 + (z1 - z0) * 0.6
        if xb - xa < 60 or y1 - y0 < 60 or zb - za < 25:
            return
        self.p(f"fundo-{nome}-cb", xa, y0, za, xb, y1, za + e, mat)
        self.p(f"fundo-{nome}-ce", xa, y0, za + e, xa + e, y1, zb, mat)
        self.p(f"fundo-{nome}-cd", xb - e, y0, za + e, xb, y1, zb, mat)
        self.p(f"fundo-{nome}-cf", xa + e, y0, za + e, xb - e, y0 + e, zb, mat)

    def roupas(self, nome: str, x0: float, x1: float, z: float, alto: float) -> None:
        """Varão com roupas penduradas (atrás de porta de guarda-roupa)."""
        self.p(f"{nome}-varao", x0, -12, z - 24, x1, 12, z, self.metal)
        tons = ("#5B6B7A", "#D9CFC0", "#8A4B3C", "#F2EFE9", "#3C4A3E", "#B9A58C")
        meia = min(self.d * 0.72, 260.0)
        n = int((x1 - x0 - 60) // 75)
        for i in range(n):
            x = x0 + 50 + i * 75
            tom = self.cena.material(f"roupa-{i % 6}", tons[i % 6], rugosidade=0.95,
                                     textura="tecido")  # fmt: skip
            comp = alto * (0.8, 0.62, 0.7, 0.9, 0.66)[i % 5]
            self.p(f"{nome}-roupa{i}", x, -meia, z - 45 - comp, x + 38, meia, z - 45, tom,
                   chanfro=12)  # fmt: skip

    def p(
        self, nome: str, x0: float, y0: float, z0: float, x1: float, y1: float, z1: float,
        material: str | None = None, chanfro: float = 0.0, extras: dict[str, str] | None = None,
    ) -> None:  # fmt: skip
        caixa = (x0, y0, z0, x1, y1, z1)
        marcas = {**self._extras, **(extras or {})}
        self.pecas.append(Peca(nome, caixa, material or self.mat, chanfro, marcas))

    def malha(self, nome: str, malha: enfeites3d.Malha, material: str | None = None) -> None:
        xs, ys, zs = zip(*malha[0], strict=True)
        caixa = (min(xs), min(ys), min(zs), max(xs), max(ys), max(zs))
        self.pecas.append(
            Peca(nome, caixa, material or self.mat, extras=dict(self._extras), malha=malha)
        )

    def torno(
        self, nome: str, origem: enfeites3d.Vetor3, perfil: enfeites3d.Perfil,
        material: str | None = None, eixo: enfeites3d.Vetor3 = enfeites3d.CIMA,
        lados: int = enfeites3d.LADOS,
    ) -> None:  # fmt: skip
        """Peça redonda: ``perfil`` (raio, altura) girado em volta do ``eixo``."""
        self.malha(nome, enfeites3d.tornear(origem, perfil, eixo, lados), material)

    def _mat(self, nome: str, **extra: Any) -> str:
        return self.cena.material(nome, CORES_PADRAO[nome], **extra)

    @property
    def sombra(self) -> str:
        return self._mat("sombra", rugosidade=0.9)

    @property
    def metal(self) -> str:
        return self._mat("metal", rugosidade=0.3, metal=True)

    @property
    def metal_preto(self) -> str:
        return self.cena.material("metal_preto", "#1C1C1D", rugosidade=0.45)

    def pes(
        self, altura: float, lado: float = 40.0, recuo: float = 60.0,
        pontos: list[tuple[float, float]] | None = None,
    ) -> None:  # fmt: skip
        """Quatro pés no estilo escolhido: quadrado (metal, o padrão), palito (fino, na cor
        do móvel), metálico fino ou nenhum (rodapé recuado escuro). ``pontos``: centros dos
        pés para quem não é retângulo (sofá em L); o rodapé segue o contorno recuado."""
        w, d, estilo = self.w, self.d, self.m.pes or "quadrado"
        if pontos is not None:
            self._pes_em(altura, lado, recuo, pontos, estilo)
            return
        if estilo == "rodape":
            self.p("rodape", -w + recuo, -d + recuo, self.base, w - recuo, d - recuo,
                   self.base + altura, self.sombra)  # fmt: skip
            return
        mat, chanfro = self.metal, 0.0
        if estilo == "palito":
            lado, recuo, mat, chanfro = lado * 0.7, recuo + 10, self.mat, lado * 0.3
        elif estilo == "metalico":
            lado = 18.0
        xs, ys = (-w + recuo, w - recuo - lado), (-d + recuo, d - recuo - lado)
        for i, (x, y) in enumerate((x, y) for y in ys for x in xs):
            self.p(f"pe{i}", x, y, self.base, x + lado, y + lado, self.base + altura, mat,
                   chanfro=chanfro)  # fmt: skip

    def _pes_em(
        self, altura: float, lado: float, recuo: float, pontos: list[tuple[float, float]],
        estilo: str,
    ) -> None:  # fmt: skip
        if estilo == "rodape":  # sem pé: rodapé escuro recuado nos dois trechos do L
            w, d, b = self.w, self.d, geometria.braco_l(self.m)
            s = -1.0 if self.m.lado_l == "direita" else 1.0
            trechos = ((-w + recuo, -d + recuo, w - recuo, -d + b - recuo),
                       (w - b + recuo, -d + b - recuo, w - recuo, d - recuo))  # fmt: skip
            for nome, (x0, y0, x1, y1) in zip(("rodape", "rodape-l"), trechos, strict=True):
                xa, xb = sorted((x0 * s, x1 * s))
                self.p(nome, xa, y0, self.base, xb, y1, self.base + altura, self.sombra)
            return
        mat, chanfro = self.metal, 0.0
        if estilo == "palito":
            lado, mat, chanfro = lado * 0.7, self.mat, lado * 0.3
        elif estilo == "metalico":
            lado = 18.0
        for i, (x, y) in enumerate(pontos):
            self.p(f"pe{i}", x - lado / 2, y - lado / 2, self.base, x + lado / 2, y + lado / 2,
                   self.base + altura, mat, chanfro=chanfro)  # fmt: skip

    def puxador(
        self, nome: str, x: float, y: float, z: float, comprido: float, deitado: bool
    ) -> None:
        """Puxador centrado em (x, z) na face ``y`` da frente, no estilo escolhido: barra
        (metal), botão, perfil de alumínio (longo e fino) ou cava (recorte escuro, sem
        puxador saliente)."""
        estilo = self.m.puxador or "barra"
        if estilo == "botao":
            self.p(nome, x - 14, y, z - 14, x + 14, y + 22, z + 14, self.metal, chanfro=12)
            return
        if estilo == "cava":
            c, e, mat, sai = comprido * 1.4, 12.0, self.sombra, 1.0
        elif estilo == "perfil":
            c, e, mat, sai = comprido * 1.6, 10.0, self.metal, 12.0
        else:
            c, e, mat, sai = comprido, 16.0, self.metal, 25.0
        if deitado:
            self.p(nome, x - c / 2, y, z - e / 2, x + c / 2, y + sai, z + e / 2, mat)
        else:
            self.p(nome, x - e / 2, y, z - c / 2, x + e / 2, y + sai, z + c / 2, mat)

    # -- tipos

    def cama(self) -> None:
        w, d, base, topo = self.w, self.d, self.base, self.topo
        colchao = self._mat("colchao", rugosidade=0.9, textura="tecido")
        edredom = self._mat("edredom", rugosidade=0.95, textura="tecido")
        trav = self._mat("travesseiro", rugosidade=0.95, textura="tecido")
        self.p("rodape", -w + 60, -d + 120, base, w - 60, d - 60, base + 100, self.sombra)
        self.p("base", -w, -d + 60, base + 100, w, d, topo - 250, chanfro=15)
        self.p("colchao", -w + 15, -d + 75, topo - 250, w - 15, d - 15, topo - 30, colchao, 50)
        inicio = -d + 75 + (2 * d) * 0.32  # o edredom cobre os 2/3 do pé, caindo pelos lados
        self.p("edredom", -w - 25, inicio, topo - 200, w + 25, d + 25, topo, edredom, 60)
        self.p("dobra", -w - 15, inicio, topo, w + 15, inicio + 200, topo + 35, edredom, 30)
        if getattr(
            self.cena, "decorar", False
        ):  # manta no pé da cama, caindo pelos lados (só na foto)
            manta = self.cena.material("deco-manta", decoracao.CORES_DECORACAO["manta"],
                                       rugosidade=1.0, textura="tecido")  # fmt: skip
            self.p("manta", -w - 45, d - 480, topo - 260, w + 45, d + 45, topo + 22, manta, 15,
                   extras={"decoracao": "manta"})  # fmt: skip
        altura_cab = max(topo + 450, 1000.0)
        self.p("cabeceira", -w - 20, -d, base, w + 20, -d + 80, altura_cab, chanfro=35)
        n = 2 if self.m.largura.valor >= 1200 else 1
        larg = (2 * w - 80 * (n + 1)) / n
        for i in range(n):
            x0 = -w + 80 + i * (larg + 80)
            self.p(
                f"travesseiro{i}",
                x0,
                -d + 110,
                topo - 30,
                x0 + larg,
                -d + 490,
                topo + 130,
                trav,
                70,
            )

    def sofa_cama(self) -> None:
        """Retrátil: corpo com encosto e braços largos; cada assento é um bloco estofado que
        vem para a frente (nas pontas ou todos) e as almofadas das costas ficam soltas."""
        w, d, base, topo = self.w, self.d, self.base, self.topo
        s = sala_planejada.sofa_cama(self.m)
        assento, pe = min(430.0, self.h * 0.5), 70.0
        self.p("base", -w + 10, -d + 10, base + pe, w - 10, s.corpo - 40, base + assento - 170)
        for i, (x, y) in enumerate(
            (x, y) for y in (-d + 50, s.corpo - 110) for x in (-w + 50, w - 110)
        ):
            self.p(f"pe{i}", x, y, base, x + 60, y + 60, base + pe, self.metal)
        self.p("encosto", -w + 8, -d, base + pe, w - 8, s.encosto, topo - 130, chanfro=45)
        for nome, x0 in (("braco-e", -w), ("braco-d", w - s.braco)):
            self.p(nome, x0, -d + 4, base + pe + 2, x0 + s.braco, s.corpo, base + assento + 170,
                   chanfro=45)  # fmt: skip
        fundo = s.corpo - s.encosto  # quanto cada assento tem de fundo, recolhido
        esticado = any(a.esticado for a in s.assentos)
        for i, a in enumerate(s.assentos):
            x0, x1 = a.x0 + 4, a.x1 - 4
            # recolhido, todos esticam; já esticado no desenho, recolhem os que estão fora
            move = a.esticado or not esticado
            corrida = a.frente - s.corpo if a.esticado else fundo
            mov = corre(dy=-corrida if a.esticado else corrida)
            acao = ("sofa", "Sofá-cama", mov)

            # capitonê: a costura divide o estofado em gomos
            def gomos(nome: str, ya: float, yb: float, baixa: float = 0.0,
                      x0: float = x0, x1: float = x1) -> None:  # fmt: skip
                n = max(1, round((yb - ya) / 330))
                passo = (yb - ya) / n
                for g in range(n):
                    for j in range(2):
                        xa = x0 + j * (x1 - x0) / 2 + baixa
                        z = base + assento
                        self.p(f"{nome}{g}{j}", xa, ya + g * passo + baixa, z - 175 + baixa,
                               xa + (x1 - x0) / 2 - 2 * baixa, ya + (g + 1) * passo - baixa,
                               z - baixa, chanfro=22)  # fmt: skip

            if not move:
                gomos(f"almofada{i}", s.encosto, a.frente)
            else:
                # o que fica para trás quando o assento vai: por baixo dele, 3 mm menor
                gomos(f"almofada{i}9", s.encosto, s.encosto + min(corrida, fundo), 3.0)
                if corrida > fundo:  # estica mais que o próprio fundo: a emenda do meio
                    with self.agindo(*acao[:2], corre(dy=fundo - corrida), aberta=True):
                        gomos(f"almofada{i}8", s.encosto + fundo, s.encosto + corrida, 2.0)
                with self.agindo(*acao, aberta=a.esticado):
                    gomos(f"almofada{i}", a.frente - fundo, a.frente)
                    # a gaveta do assento, apoiada no piso pela frente
                    folga = 12 if a.esticado else 44
                    self.p(f"estrutura{i}", x0 + 6, a.frente - fundo + 20, base + pe + 2, x1 - 6,
                           a.frente - folga, base + assento - 172, chanfro=15)  # fmt: skip
                    for j, x in enumerate((x0 + 30, x1 - 80)):
                        self.p(f"pe{4 + 2 * i + j}", x, a.frente - 98, base, x + 50,
                               a.frente - 48, base + pe, self.metal)  # fmt: skip
            self.p(f"encosto{i}", x0 + 6, s.encosto - 90, base + assento - 10, x1 - 6,
                   s.encosto + 170, topo, chanfro=85)  # fmt: skip

    def assento(self) -> None:
        w, d, base, topo = self.w, self.d, self.base, self.topo
        enc, braco = min(200.0, d / 3), min(150.0, w / 4)
        assento = min(450.0, self.h * 0.55)
        pe = 100.0
        self.pes(pe)
        self.p("base", -w, -d, base + pe, w, d, base + assento - 120, chanfro=20)
        self.p("encosto", -w, -d, base + pe, w, -d + enc, topo, chanfro=40)
        alt_braco = base + min(650.0, self.h * 0.75)
        self.p("braco-e", -w, -d + enc, base + pe, -w + braco, d, alt_braco, chanfro=45)
        self.p("braco-d", w - braco, -d + enc, base + pe, w, d, alt_braco, chanfro=45)
        livre = 2 * (w - braco)
        n = 1 if livre < 1100 else 2 if livre < 1900 else 3
        larg = (livre - 20 * (n - 1)) / n
        for i in range(n):
            x0 = -w + braco + i * (larg + 20)
            self.p(
                f"almofada{i}",
                x0,
                -d + enc,
                base + assento - 120,
                x0 + larg,
                d - 10,
                base + assento,
                chanfro=55,
            )
            self.p(
                f"encosto{i}",
                x0 + 10,
                -d + enc,
                base + assento,
                x0 + larg - 10,
                -d + enc + 170,
                topo - 50,
                chanfro=70,
            )

    def assento_l(self) -> None:
        """Sofá de canto: trecho das costas (largura toda) e trecho do braço do L, que vem
        para a frente do lado ``lado_l`` (esquerda de quem olha de frente = +x). Encosto
        nas costas e na lateral de fora do braço; braços nas duas pontas; almofadas de
        assento e de costas nos dois trechos (o canto fica com o trecho das costas)."""
        w, d, base, topo = self.w, self.d, self.base, self.topo
        b = geometria.braco_l(self.m)
        enc, braco = min(200.0, b / 6), min(150.0, w / 4, d / 4)
        assento = min(450.0, self.h * 0.55)
        pe, alt_braco = 100.0, base + min(650.0, self.h * 0.75)
        s = -1.0 if self.m.lado_l == "direita" else 1.0

        def q(nome: str, x0: float, y0: float, z0: float, x1: float, y1: float, z1: float,
              material: str | None = None, chanfro: float = 0.0) -> None:  # fmt: skip
            xa, xb = sorted((x0 * s, x1 * s))
            self.p(nome, xa, y0, z0, xb, y1, z1, material, chanfro)

        r = 60.0  # recuo dos pés
        pes = [(-w + r, -d + r), (w - r, -d + r), (w - r, d - r), (w - b + r, d - r),
               (w - b + r, -d + b - r), (-w + r, -d + b - r)]  # fmt: skip
        self.pes(pe, pontos=[(x * s, y) for x, y in pes])
        # estrutura: os dois trechos
        q("base", -w, -d, base + pe, w, -d + b, base + assento - 120, chanfro=20)
        q("base-l", w - b, -d + b, base + pe, w, d, base + assento - 120, chanfro=20)
        q("encosto", -w, -d, base + pe, w, -d + enc, topo, chanfro=40)
        q("encosto-l", w - enc, -d + enc, base + pe, w, d - braco, topo, chanfro=40)
        q("braco-e", -w, -d + enc, base + pe, -w + braco, -d + b, alt_braco, chanfro=45)
        q("braco-d", w - b, d - braco, base + pe, w, d, alt_braco, chanfro=45)
        # almofadas do trecho das costas (com o canto) e do trecho do braço
        costas = (-w + braco, w - enc)
        lado = (-d + b, d - braco)
        fundo = 170.0
        for i, (x0, x1) in enumerate(_divide(*costas)):
            q(f"almofada{i}", x0, -d + enc, base + assento - 120, x1, -d + b - 10,
              base + assento, chanfro=55)  # fmt: skip
            x1e = min(x1, w - enc - fundo)
            if x1e - x0 > 150:
                q(f"encosto{i}", x0 + 10, -d + enc, base + assento, x1e - 10, -d + enc + fundo,
                  topo - 50, chanfro=70)  # fmt: skip
        n = len(_divide(*costas))
        q(f"encosto{n}", w - enc - fundo, -d + enc, base + assento, w - enc, -d + b,
          topo - 50, chanfro=70)  # fmt: skip
        for j, (y0, y1) in enumerate(_divide(*lado)):
            k = n + 1 + j
            q(f"almofada{k}", w - b + 10, y0 + 10, base + assento - 120, w - enc, y1,
              base + assento, chanfro=55)  # fmt: skip
            q(f"encosto{k}", w - enc - fundo, y0 + 10, base + assento, w - enc, y1 - 10,
              topo - 50, chanfro=70)  # fmt: skip

    def cadeira(self) -> None:
        if cozinha_planejada.eh_banqueta(self.m):
            self.banqueta()
            return
        w, d, base, topo = self.w, self.d, self.base, self.topo
        for i, (x, y) in enumerate(
            ((-w + 20, -d + 20), (w - 50, -d + 20), (-w + 20, d - 50), (w - 50, d - 50))
        ):
            self.p(f"pe{i}", x, y, base, x + 30, y + 30, base + 430)
        if self.m.modelo == "estofada":  # assento e encosto cheios, régua de madeira em cima
            madeira = self.cena.material("madeira_cadeira", "#A9825E", rugosidade=0.45,
                                         textura="madeira", tabuas=False)  # fmt: skip
            pano = self.cena.material(f"{self.mat}-tecido", self.cena.materiais[self.mat]["cor"],
                                      rugosidade=0.9, textura="tecido")  # fmt: skip
            self.pecas = [replace(p, material=madeira) for p in self.pecas]
            self.p("assento", -w, -d + 40, base + 400, w, d, base + 490, pano, chanfro=30)
            self.p("encosto", -w, -d, base + 400, w, -d + 75, topo - 30, pano, chanfro=28)
            self.p("regua", -w, -d + 5, topo - 32, w, -d + 70, topo, madeira, chanfro=8)
            return
        self.p("assento", -w, -d, base + 430, w, d, base + 470, chanfro=12)
        self.p("encosto", -w + 20, -d, base + 470, w - 20, -d + 30, topo, chanfro=12)

    def mesa(self) -> None:
        w, d, base, topo = self.w, self.d, self.base, self.topo
        self.p("tampo", -w, -d, topo - 30, w, d, topo, chanfro=6)
        estilo = self.m.pes or "quadrado"
        if estilo != "quadrado":
            self.pes(topo - 30 - base, lado=50, recuo=30)
            return
        for i, (x, y) in enumerate(
            ((-w + 30, -d + 30), (w - 80, -d + 30), (-w + 30, d - 80), (w - 80, d - 80))
        ):
            self.p(f"pe{i}", x, y, base, x + 50, y + 50, topo - 30, chanfro=4)

    def tela(self) -> None:
        w, d, base, topo = self.w, self.d, self.base, self.topo
        moldura = self._mat("moldura", rugosidade=0.4)
        tela = self._mat("tela", rugosidade=0.08)
        self.p("moldura", -w, -d, base, w, d, topo, moldura, 6)
        with self.agindo("tela", "TV", tipo="tela"):
            self.p("tela", -w + 12, d - 2, base + 12, w - 12, d + 1, topo - 12, tela)

    def portas(self) -> None:
        w, d, base, topo, r, fr = self.w, self.d, self.base, self.topo, self.RODAPE, self.FRESTA
        self.p("rodape", -w + 40, -d, base, w - 40, d - 60, base + r, self.sombra)
        correr = self.m.portas == "correr"
        # de correr, a folha de trás fica na frente do corpo (1 mm de folga): com a face no
        # mesmo plano da frente do corpo ela "piscava" no 3D quando tinha outra cor
        yc = d - (41 if correr else 20)
        self.oco("corpo", -w, -d, base + r, w, yc, topo)
        if self.h - r > 1500:  # guarda-roupa: maleiro em cima e roupa pendurada
            self.p("interna0", -w + 18, -d + 18, topo - 380, w - 18, yc - 5, topo - 362)
            self.roupas("interna", -w + 18, w - 18, topo - 410, topo - base - r - 520)
        else:
            for k in (1, 2):
                z = base + r + k * (self.h - r) / 3
                self.p(f"interna{k}", -w + 18, -d + 18, z, w - 18, yc - 5, z + 18)
        alto, meio = base + r + fr, (base + r + topo) / 2
        if correr:  # duas folhas, uma na frente da outra
            for i, (x0, x1, y) in enumerate(((-w, fr, d - 40), (-fr, w, d - 20))):
                with self.agindo(
                    f"porta{i}", "Porta de correr", corre(w - fr if i == 0 else fr - w)
                ):
                    self.p(f"folha{i}", x0, y, alto, x1, y + 20, topo - fr, chanfro=3)
                    x = -w + 60 if i == 0 else w - 75
                    self.puxador(f"puxador{i}", x + 7.5, y + 20, meio, 500, deitado=False)
            return
        n = max(1, round(2 * w / 500))
        larg = 2 * w / n
        for i in range(n):
            x0 = -w + i * larg
            giro = dobradica(x0, d, 1) if i % 2 == 0 else dobradica(x0 + larg, d, -1)
            with self.agindo(f"porta{i}", "Porta", giro):
                self.p(f"folha{i}", x0 + fr / 2, d - 20, alto, x0 + larg - fr / 2, d, topo - fr,
                       chanfro=3)  # fmt: skip
                # puxador do lado que abre: as folhas abrem aos pares, a partir do meio do par
                x = x0 + larg - 50 if i % 2 == 0 else x0 + 35
                self.puxador(f"puxador{i}", x + 7.5, d, meio, 300, deitado=False)

    def gavetas(self) -> None:
        w, d, base, topo, fr = self.w, self.d, self.base, self.topo, self.FRESTA
        pe = 80.0 if self.base == 0 else 0.0
        if pe:
            self.pes(pe, lado=35, recuo=40)
        self.p("corpo", -w, -d, base + pe, w, d - 18, topo, chanfro=4)
        n = max(1, min(6, round((self.h - pe) / 220)))
        alt = (topo - base - pe) / n
        for i in range(n):
            z0 = base + pe + i * alt
            with self.agindo(f"gaveta{i}", "Gaveta", corre(dy=2 * d * 0.65)):
                self.p(f"gaveta{i}", -w + fr, d - 18, z0 + fr, w - fr, d, z0 + alt - fr, chanfro=3)
                self.puxador(f"puxador{i}", 0, d, z0 + alt / 2, 120, deitado=True)
                self.caixa_gaveta(f"gaveta{i}", -w, w, z0, z0 + alt, -d + 25, d - 18)

    def pia(self) -> None:
        """Gabinete com portas, bancada de pedra, cuba embutida e torneira atrás dela."""
        w, d, base, topo, r, fr = self.w, self.d, self.base, self.topo, self.RODAPE, self.FRESTA
        if eh_cuba(self.m):  # só a cuba, na bancada de outro móvel: aba de inox e o fundo
            inox = self._mat("inox", rugosidade=0.25, metal=True)
            self.p("cuba", -w, -d, base, w, d - 90, base + 4, inox, chanfro=3)
            fundo = self.cena.material("cuba_fundo", "#6E7175", rugosidade=0.35, metal=True)
            self.p("fundo", -w + 25, -d + 85, base + 3, w - 25, d - 115, base + 5, fundo)
            with self.agindo("torneira", "Torneira", tipo="agua", raio=7.0, ate=base + 6,
                             pontos=((0.0, -d + 227, base + 250),)):  # fmt: skip
                self.p("torneira0", -16, -d + 25, base, 16, -d + 57, base + 360, inox, chanfro=12)
                self.p("torneira1", -13, -d + 30, base + 334, 13, -d + 240, base + 360, inox,
                       chanfro=10)  # fmt: skip
                self.p("torneira2", -13, -d + 214, base + 250, 13, -d + 240, base + 350, inox,
                       chanfro=10)  # fmt: skip
            return
        tampo = 30.0
        self.p("rodape", -w + 40, -d, base, w - 40, d - 60, base + r, self.sombra)
        self.oco("corpo", -w, -d, base + r, w, d - 40, topo - tampo)
        n = max(1, round(2 * w / 450))
        larg = 2 * w / n
        alto, baixo = topo - tampo - fr, base + r + fr
        for i in range(n):
            x0 = -w + i * larg
            giro = dobradica(x0, d - 20, 1) if i % 2 == 0 else dobradica(x0 + larg, d - 20, -1)
            with self.agindo(f"porta{i}", "Porta", giro):
                self.p(f"folha{i}", x0 + fr / 2, d - 40, baixo, x0 + larg - fr / 2, d - 20, alto,
                       chanfro=3)  # fmt: skip
                x = x0 + larg - 50 if i % 2 == 0 else x0 + 35
                self.puxador(f"puxador{i}", x + 7.5, d - 20, alto - 125, 150, deitado=False)
        pedra = self._mat("pedra", rugosidade=0.25)
        self.p("bancada", -w, -d, topo - tampo, w, d + 20, topo, pedra, chanfro=3)
        cw, cd = min(250.0, w * 0.4), min(200.0, d * 0.4)
        inox = self._mat("inox", rugosidade=0.25, metal=True)
        self.p("cuba", -cw, -cd, topo - 2, cw, cd, topo + 1, inox, chanfro=8)
        ty = -cd - min(70.0, d - cd - 15)
        with self.agindo("torneira", "Torneira", tipo="agua", raio=7.0, ate=topo + 2,
                         pontos=((0.0, ty + 158, topo + 220),)):  # fmt: skip
            self.p("torneira0", -18, ty - 18, topo, 18, ty + 18, topo + 260, inox, chanfro=8)
            self.p("torneira1", -12, ty, topo + 220, 12, ty + 170, topo + 250, inox, chanfro=6)

    def fogao(self) -> None:
        """Fogão de piso (forno com porta de vidro) ou cooktop na bancada; bocas em cima."""
        w, d, base, topo = self.w, self.d, self.base, self.topo
        inox, preto = self._mat("inox", rugosidade=0.25, metal=True), self._mat("vidro_preto")
        cooktop = eh_cooktop(self.m)
        if cooktop:
            self.p("tampo", -w, -d, base, w, d, topo, preto, chanfro=6)
        else:
            self.p("corpo", -w, -d, base + 20, w, d - 20, topo - 30, inox, chanfro=6)
            self.p("tampo", -w, -d, topo - 30, w, d, topo, preto, chanfro=4)
            forno_alto = base + min(self.h - 200, 650.0)
            self.p("boca-forno", -w + 60, d - 21, base + 140, w - 60, d - 19.5, forno_alto - 20,
                   self.sombra)  # fmt: skip
            with self.agindo("porta0", "Forno", tomba(d, base + 120)):
                self.p("folha0", -w + 40, d - 19, base + 120, w - 40, d, forno_alto, preto,
                       chanfro=6)  # fmt: skip
                self.p("puxador0", -w + 80, d, forno_alto - 60, w - 80, d + 30, forno_alto - 40,
                       self.metal)  # fmt: skip
        n = 3 if w >= 350 else 2
        lado = min(2 * w / n - 80, d - 60, 200.0)
        for i in range(n):
            for j, y in enumerate((-d / 2, d / 2)):
                cx = -w + (2 * i + 1) * w / n
                k = 2 * i + j
                with self.agindo(f"boca{k}", "Boca do fogão", tipo="fogo", cor="#3F7BFF",
                                 pontos=((cx, y, topo + 60),)):  # fmt: skip
                    self.p(f"boca{k}", cx - lado / 2, y - lado / 2, topo, cx + lado / 2,
                           y + lado / 2, topo + 25, self.sombra, chanfro=lado / 2 - 1)  # fmt: skip

    def vaso(self) -> None:
        """Louça: pé, bacia, assento com tampa e caixa acoplada (ou só a bacia, suspenso)."""
        w, d, base, topo = self.w, self.d, self.base, self.topo
        suspenso = self.h < ALTURA_MIN_CAIXA
        caixa = 0.0 if suspenso else min(180.0, d * 0.3)
        bacia = base + (380.0 if not suspenso else self.h - 40)
        if not suspenso:
            self.p("pe", -w * 0.55, -d + caixa, base, w * 0.55, d - 120, bacia - 120, chanfro=60)
        else:
            self.p("pe", -w, -d, bacia - 300, w, -d + 120, bacia - 40, chanfro=40)
        self.p("bacia", -w, -d + caixa, bacia - 120 if not suspenso else bacia - 300, w, d,
               bacia, chanfro=min(w, 120.0))  # fmt: skip
        agua = self.cena.material("agua-parada", "#9DB9C4", rugosidade=0.1)
        self.torno("agua", (0, caixa / 2, bacia + 1), [(min(w, d) * 0.6, 0), (0, 0.5)], agua)
        with self.agindo("tampa", "Tampa do vaso", tomba(-d + caixa + 30, bacia, 78.0)):
            self.p("assento", -w, -d + caixa + 30, bacia, w, d, bacia + 40, chanfro=min(w, 110.0))
        if not suspenso:
            self.p("caixa", -w, -d, base + 380, w, -d + caixa, topo, chanfro=30)
            self.p("botao", -30, -d + caixa / 2 - 30, topo, 30, -d + caixa / 2 + 30, topo + 8,
                   self.metal, chanfro=20)  # fmt: skip

    def box(self) -> None:
        """Piso do box rebaixado, duas folhas de vidro de correr na frente e perfis."""
        w, d, base, topo = self.w, self.d, self.base, self.topo
        vidro = self.cena.material("vidro", CORES_PADRAO["vidro"], vidro=True)
        self.p("corpo", -w, -d, base, w, d - 60, base + 8)  # piso do box, sobre o piso
        with self.agindo("porta0", "Box", corre(w * 0.9 - 20)):
            self.p("vidro0", -w + 20, d - 40, base + 20, w * 0.1, d - 30, topo - 40, vidro)
        self.p("vidro1", -w * 0.1, d - 60, base + 20, w - 20, d - 50, topo - 40, vidro)
        self.p("perfil0", -w, d - 70, topo - 40, w, d - 20, topo, self.metal)
        self.p("perfil1", -w, d - 70, base, w, d - 20, base + 20, self.metal)
        self.p("perfil2", -w, d - 70, base, -w + 20, d - 20, topo, self.metal)
        self.p("perfil3", w - 20, d - 70, base, w, d - 20, topo, self.metal)

    def beliche(self) -> None:
        """Quatro postes, duas camas (embaixo e em cima, com grade), colchões e escada na
        frente, do lado direito."""
        w, d, base, topo = self.w, self.d, self.base, self.topo
        colchao = self._mat("colchao", rugosidade=0.9, textura="tecido")
        edredom = self._mat("edredom", rugosidade=0.95, textura="tecido")
        p = 60.0
        for i, (x, y) in enumerate(((-w, -d), (w - p, -d), (-w, d - p), (w - p, d - p))):
            self.p(f"poste{i}", x, y, base, x + p, y + p, topo, chanfro=6)
        for k, z in enumerate((base + 300, base + 1150)):
            self.p(f"estrado{k}", -w + p, -d + p, z - 60, w - p, d - p, z, chanfro=4)
            self.p(f"colchao{k}", -w + p + 10, -d + p + 10, z, w - p - 10, d - p - 10, z + 160,
                   colchao, 40)  # fmt: skip
            self.p(f"edredom{k}", -w + p + 5, -d + (d * 0.5), z + 120, w - p - 5, d - p - 5,
                   z + 175, edredom, 40)  # fmt: skip
        # grade de proteção em cima (fundo e frente até a escada)
        self.p("grade0", -w + p, -d, base + 1350, w - p, -d + 30, base + 1450, chanfro=4)
        self.p("grade1", -w + p, d - 30, base + 1350, w - p - 420, d, base + 1450, chanfro=4)
        # escada: dois banzos e degraus na frente, junto ao poste da direita
        ex0, ex1 = w - p - 400, w - p - 20
        for j, x in enumerate((ex0, ex1)):
            self.p(f"banzo{j}", x - 20, d, base, x + 20, d + 40, base + 1450, chanfro=4)
        for k in range(4):
            z = base + 300 + k * 280
            self.p(f"degrau{k}", ex0, d + 5, z, ex1, d + 35, z + 30, chanfro=4)

    def cadeira_giratoria(self) -> None:
        """Base em estrela (cinco patas como cruz + diagonal), coluna, assento e encosto."""
        w, d, base, topo = self.w, self.d, self.base, self.topo
        preto = self._mat("sombra", rugosidade=0.6)
        r = min(w, d) * 0.9
        self.p("pata0", -r, -30, base + 40, r, 30, base + 80, preto, chanfro=10)
        self.p("pata1", -30, -r, base + 40, 30, r, base + 80, preto, chanfro=10)
        for i, (x, y) in enumerate(((-r, 0), (r, 0), (0, -r), (0, r))):
            self.p(
                f"rodizio{i}", x - 30, y - 30, base, x + 30, y + 30, base + 50, preto, chanfro=25
            )
        self.p("coluna", -30, -30, base + 80, 30, 30, base + 430, self.metal, chanfro=10)
        self.p("assento", -w * 0.8, -d * 0.75, base + 430, w * 0.8, d * 0.8, base + 510, chanfro=35)
        self.p("encosto", -w * 0.7, -d * 0.9, base + 560, w * 0.7, -d * 0.72, topo, chanfro=40)
        # haste que prende o encosto no assento (sem ela o encosto fica solto no ar)
        self.p("coluna1", -30, -d * 0.86, base + 470, 30, -d * 0.76, base + 600, self.metal)

    def monitor(self) -> None:
        """Monitor: tela fina (moldura com o vidro na frente) sobre haste e pé achatado."""
        w, d, base, topo = self.w, self.d, self.base, self.topo
        tela = self._mat("tela", rugosidade=0.08)
        baixo = base + max(60.0, self.h * 0.22)  # borda de baixo da tela
        self.p("suporte0", -w * 0.35, -d, base, w * 0.35, d * 0.7, base + 12, chanfro=6)
        self.p("suporte1", -25, -50, base + 12, 25, -20, baixo + 60, chanfro=8)
        self.p("moldura", -w, -20, baixo, w, 10, topo, chanfro=6)
        with self.agindo("tela", "Monitor", tipo="tela"):
            self.p("tela", -w + 8, 10, baixo + 8, w - 8, 12, topo - 8, tela)

    def notebook(self) -> None:
        """Notebook aberto: base com teclado e a tampa em pé atrás, com a tela para a frente."""
        w, d, base, topo = self.w, self.d, self.base, self.topo
        tela = self._mat("tela", rugosidade=0.08)
        escuro = self._mat("sombra", rugosidade=0.6)
        self.p("corpo", -w, -d + 10, base, w, d, base + 18, chanfro=6)
        fundo = -d + 35 + (2 * d) * 0.45
        self.p("teclas", -w + 25, -d + 35, base + 18, w - 25, fundo, base + 20, escuro)
        self.p("tampa", -w, -d, base + 10, w, -d + 8, topo, chanfro=4)
        with self.agindo("tela", "Notebook", tipo="tela"):
            self.p("tela", -w + 12, -d + 8, base + 30, w - 12, -d + 10, topo - 12, tela)

    def gabinete(self) -> None:
        """Gabinete (torre): caixa com painel da frente escuro, botão e pezinhos."""
        w, d, base, topo = self.w, self.d, self.base, self.topo
        frente = self._mat("vidro_preto", rugosidade=0.25)
        self.p("rodape", -w + 15, -d + 20, base, w - 15, d - 20, base + 20, self.sombra)
        self.p("corpo", -w, -d, base + 20, w, d - 8, topo, chanfro=6)
        self.p("frente", -w + 6, d - 8, base + 30, w - 6, d, topo - 10, frente, chanfro=4)
        self.p("botao", -12, d, topo - 50, 12, d + 4, topo - 26, self.metal, chanfro=10)

    def churrasqueira(self) -> None:
        """Churrasqueira de alvenaria (tijolinho à vista): base com nicho de lenha, bancada
        de granito, boca do fogo com braseiro e grelha, viga e coifa rebocadas em degraus
        afinando até a chaminé. Medidas em ``interiores_core.churrasqueira``."""
        md = churrasqueira.medidas(self.m)
        w, d, z0 = md.w, md.d, self.base
        bx0, by0, bx1, _ = md.boca
        reboco = self._mat("reboco", rugosidade=0.85, textura="pintura")
        granito = self._mat("granito", rugosidade=0.2)
        fuligem = self._mat("fuligem", rugosidade=0.95)
        lenha = self._mat("lenha", rugosidade=0.9, textura="madeira", tabuas=False)
        tampo0 = z0 + md.bancada - churrasqueira.TAMPO
        # base: dois pilares, fundo, piso e teto do nicho da lenha
        self.p("pilar-e", -w, -d, z0, bx0, d, tampo0)
        self.p("pilar-d", bx1, -d, z0, w, d, tampo0)
        self.p("fundo", bx0, -d, z0, bx1, by0, tampo0)
        self.p("piso-nicho", bx0, by0, z0, bx1, d, z0 + 100)
        self.p("teto-nicho", bx0, by0, tampo0 - 100, bx1, d, tampo0)
        self.p("nicho", bx0, by0, z0 + 100, bx1, by0 + 5, tampo0 - 100, fuligem)
        r = min(60.0, (tampo0 - z0 - 200) / 6)
        for i, (y, z) in enumerate(
            ((by0 + 60, 0), (by0 + 60 + 2.2 * r, 0), (by0 + 60 + 1.1 * r, 1.8 * r))
        ):
            self.p(f"lenha{i}", bx0 + 40, y, z0 + 100 + z, bx1 - 40, y + 2 * r,
                   z0 + 100 + z + 2 * r, lenha, chanfro=r - 1)  # fmt: skip
        self.p("tampo", -w, -d, tampo0, w, d + 30, z0 + md.bancada, granito, chanfro=3)
        # boca do fogo
        zb, zv = z0 + md.bancada, z0 + md.viga
        self.p("lateral-e", -w, -d, zb, bx0, d, zv)
        self.p("lateral-d", bx1, -d, zb, w, d, zv)
        self.p("fundo-fogo", bx0, -d, zb, bx1, by0, zv)
        with self.agindo("fogo", "Fogo da churrasqueira", tipo="fogo", cor="#FF5A1E",
                         pontos=(((bx0 + bx1) / 2, 0.0, zb + 150),)):  # fmt: skip
            self.p("braseiro", bx0, by0, zb, bx1, d - 20, zb + 15, fuligem)
        self.p("fuligem", bx0, by0, zb + 15, bx1, by0 + 5, zv, fuligem)
        zg = z0 + md.grelha
        n = max(3, int((bx1 - bx0 - 40) // 30))
        for i in range(n):
            x = bx0 + 20 + i * (bx1 - bx0 - 40) / max(1, n - 1)
            self.p(f"grelha{i}", x - 3, by0 + 20, zg, x + 3, d - 40, zg + 6, self.metal)
        for j, y in enumerate((by0 + 30, d - 60)):
            self.p(f"grelha{n + j}", bx0 + 10, y, zg - 8, bx1 - 10, y + 10, zg, self.metal)
        if churrasqueira.eh_revestida(self.m):  # torre reta: placas até o teto
            topo = z0 + md.topo
            n = max(1, round((topo - zv) / 600))
            passo = (topo - zv) / n
            self.p("miolo", -w + 4, -d, zv, w - 4, d - 4, topo, self.sombra)
            for i in range(n):  # 3 mm de rejunte entre as placas
                self.p(f"coifa{i}", -w, -d, zv + i * passo, w, d, zv + (i + 1) * passo - 3)
            return
        # viga, coifa em degraus e chaminé
        zc = z0 + md.coifa
        self.p("coifa", -w - 10, -d, zv, w + 10, d + 20, zc, reboco, chanfro=4)
        cx0, _, cx1, cy1 = md.chamine_ret
        n = churrasqueira.DEGRAUS_COIFA
        alto = (md.chamine - md.coifa) / n
        for i in range(n):
            t = i / n
            meia = w + (cx1 - w) * t
            frente = d + (cy1 - d) * t
            self.p(f"coifa{i}", -meia, -d, zc + i * alto, meia, frente, zc + (i + 1) * alto,
                   reboco, chanfro=4)  # fmt: skip
        topo = z0 + md.topo
        self.p("chamine", cx0, -d, z0 + md.chamine, cx1, cy1, topo - 60, reboco, chanfro=3)
        self.p("chamine0", cx0 - 30, -d, topo - 60, cx1 + 30, cy1 + 30, topo, reboco, chanfro=6)

    def ar_condicionado(self) -> None:
        """Split na parede: corpo arredondado, painel da frente, e embaixo a saída de ar
        recuada com a aleta e uma luz do painel."""
        w, d, base, topo = self.w, self.d, self.base, self.topo
        aleta = min(aparelhos.ALETA, self.h * 0.3)
        self.p("corpo", -w, -d, base + aleta, w, d - 15, topo, chanfro=25)
        self.p("fundo-aleta", -w, -d, base, w, d - 80, base + aleta + 5, chanfro=20)
        self.p("frente", -w + 5, d - 16, base + aleta, w - 5, d, topo - 8, chanfro=14)
        self.p("saida", -w + 30, d - 83, base + 6, w - 30, d - 79, base + aleta - 4, self.sombra)
        self.p("aleta", -w + 40, d - 75, base + aleta * 0.35, w - 40, d - 20,
               base + aleta * 0.35 + 8, chanfro=3)  # fmt: skip
        luz = self.cena.material("luz-aparelho", "#7CC4FF", rugosidade=0.3, emissao=2.0)
        self.p("luz", w - 140, d, base + aleta + 30, w - 110, d + 2, base + aleta + 40, luz)

    def ventilador_teto(self) -> None:
        """Haste do teto ao motor, motor, quatro pás em cruz e a cúpula da luz embaixo.
        A haste vai até o topo do móvel (o teto, com a elevação padrão)."""
        base, topo = self.base, self.topo
        r = aparelhos.raio_pas(self.m)
        miolo = r * aparelhos.MOTOR
        meia = r * aparelhos.LARGURA_PA
        z_pa = base + min(140.0, self.h * 0.35)
        self.p("canopla", -60, -60, topo - 40, 60, 60, topo, chanfro=28)
        self.p("haste", -12, -12, z_pa + 110, 12, 12, topo - 40, self.metal)
        self.p("motor", -miolo, -miolo, z_pa - 20, miolo, miolo, z_pa + 110, chanfro=miolo * 0.8)
        pa = self._mat("pa_teto", rugosidade=0.5, textura="madeira", tabuas=False)
        for i, (x0, y0, x1, y1) in enumerate((
            (miolo - 10, -meia, r - 15, meia),
            (-(r - 15), -meia, -miolo + 10, meia),
            (-meia, miolo - 10, meia, r - 15),
            (-meia, -(r - 15), meia, -miolo + 10),
        )):  # fmt: skip
            movs = (Movimento(),) if i == 0 else ()
            with self.agindo("pas", "Ventilador", *movs, tipo="girar"):
                self.p(f"pa{i}", x0, y0, z_pa, x1, y1, z_pa + 12, pa, chanfro=5)
        cupula = r * 0.13
        luz = self._mat("luminaria", rugosidade=0.3)
        self.p(
            "cupula", -cupula, -cupula, base, cupula, cupula, z_pa - 20, luz, chanfro=cupula * 0.9
        )

    def ventilador(self) -> None:
        """Cabeça redonda virada para a frente: grade de arame na frente e atrás (fios
        horizontais no contorno do círculo), quatro pás em cruz e o motor atrás; no piso,
        coluna e pé redondo; no alto, suporte preso na parede (costas)."""
        w, d, base, topo = self.w, self.d, self.base, self.topo
        r = aparelhos.raio_cabeca(self.m)
        zc = topo - r
        y1 = d - 10
        y0 = max(-d + (0 if self.m.ocupa_piso else 120), y1 - aparelhos.PROFUNDIDADE_CABECA)
        metal = self.metal
        # grade: aro redondo (contas pequenas em volta, a peça é sempre caixa) e fios
        # horizontais finos dentro dele, na frente e atrás
        n = max(6, round(r / 22))  # fios de cada lado do centro
        contas = max(24, round(2 * math.pi * r / 12))
        i = 0
        for y in (y1 - 5, y0):
            for k in range(contas):
                a = 2 * math.pi * k / contas
                x, z = r * math.cos(a), zc + r * math.sin(a)
                self.p(f"fio{i}", x - 5, y - 1, z - 5, x + 5, y + 6, z + 5, chanfro=2)
                i += 1
            for k in range(-n, n + 1):
                dz = k * (r - 8) / (n + 0.5)
                meia = math.sqrt(max(r * r - dz * dz, 0.0)) - 3
                if meia < 15:
                    continue
                self.p(f"fio{i}", -meia, y, zc + dz - 1.5, meia, y + 4, zc + dz + 1.5)
                i += 1
        meio_y = (y0 + y1) / 2
        miolo = r * aparelhos.MOTOR
        miolo = max(miolo, r * 0.22)
        self.p("miolo", -miolo, y1 - 24, zc - miolo, miolo, y1 + 8, zc + miolo, chanfro=miolo * 0.6)
        largura_pa = r * 0.36
        for j, (x0, z0, x1, z1) in enumerate((
            (miolo, -largura_pa / 2, r - 15, largura_pa / 2),
            (-(r - 15), -largura_pa / 2, -miolo, largura_pa / 2),
            (-largura_pa / 2, miolo, largura_pa / 2, r - 15),
            (-largura_pa / 2, -(r - 15), largura_pa / 2, -miolo),
        )):  # fmt: skip
            eixo = Movimento((0.0, meio_y, zc), (0.0, 1.0, 0.0))
            movs = (eixo,) if j == 0 else ()
            with self.agindo("pas", "Ventilador", *movs, tipo="girar"):
                self.p(f"pa{j}", x0, meio_y - 3, zc + z0, x1, meio_y + 3, zc + z1, chanfro=4)
        m = r * 0.32
        motor_y0 = max(-d, y0 - 130)
        self.p("motor", -m, motor_y0, zc - m, m, y0, zc + m, chanfro=m * 0.7)
        if self.m.ocupa_piso:
            pe = min(w, d) * 0.8
            self.p("pata", -pe, -pe, base, pe, pe, base + 35, chanfro=pe * 0.7)
            yp = (motor_y0 + y0) / 2
            self.p("coluna", -16, yp - 16, base + 35, 16, yp + 16, zc - m + 10, metal)
        else:
            self.p("suporte", -50, -d, zc - 140, 50, -d + 15, zc + 40, chanfro=6)
            self.p("suporte0", -20, -d + 15, zc - 40, 20, motor_y0 + 10, zc, metal)

    def teclado(self) -> None:
        """Teclado (base e bloco de teclas) e o mouse à direita."""
        w, d, base = self.w, self.d, self.base
        escuro = self._mat("sombra", rugosidade=0.6)
        fim = w - 110  # o mouse fica nos últimos 11 cm
        self.p("corpo", -w, -d, base, fim, d, base + 20, chanfro=6)
        self.p("teclas", -w + 12, -d + 12, base + 20, fim - 12, d - 12, base + 28, escuro)
        meio = min(55.0, d - 5)
        self.p("mouse", w - 75, -meio, base, w - 10, meio, base + 35, chanfro=25)

    def maquina(self) -> None:
        """Máquina de lavar: corpo, painel de comandos em cima e porta redonda na frente
        (ou tampa em cima, nas de abertura superior)."""
        w, d, base, topo = self.w, self.d, self.base, self.topo
        vidro = self.cena.material("vidro", CORES_PADRAO["vidro"], vidro=True)
        self.p("corpo", -w, -d, base + 20, w, d - 10, topo, chanfro=12)
        self.p("rodape", -w + 30, -d + 30, base, w - 30, d - 40, base + 20, self.sombra)
        if self.h > 950:  # abertura em cima: tampa e painel atrás
            self.p(
                "boca-maquina", -w + 70, -d + 140, topo - 1, w - 70, d - 70, topo + 1, self.sombra
            )
            with self.agindo("porta0", "Tampa da máquina", tomba(-d + 120, topo, 85.0)):
                self.p("porta0", -w + 40, -d + 120, topo + 1, w - 40, d - 40, topo + 13, vidro,
                       chanfro=10)  # fmt: skip
            self.p("painel", -w, -d, topo, w, -d + 110, topo + 120, chanfro=10)
            return
        self.p("painel", -w + 20, d - 10, topo - 140, w - 20, d, topo - 20, self.sombra, chanfro=4)
        lado = min(2 * w, self.h) * 0.55
        meio = base + 20 + (self.h - 160) / 2
        # atrás da porta: a boca escura e o tambor de inox
        centro = (0.0, d - 11, meio)
        frente = enfeites3d.FRENTE
        self.torno("boca-maquina", centro, [(lado * 0.46, 0), (lado * 0.46, 2), (0, 2)],
                   self.sombra, frente)  # fmt: skip
        self.torno("tambor", centro, [(lado * 0.36, 2), (lado * 0.36, 4), (lado * 0.33, 4),
                                      (lado * 0.33, 2)], self.metal, frente)  # fmt: skip
        giro: tuple[Movimento, ...] = (dobradica(-lado / 2, d + 22, 1),)
        # redondas: faixas deitadas com a largura da corda do círculo (as peças são caixas)
        for nome, raio, y0, y1, mat in (
            ("aro", lado / 2, d - 10, d + 10, self.metal),
            ("porta", lado * 0.39, d + 10, d + 22, self._mat("vidro_preto")),
        ):
            n = 24
            for i in range(n):
                za, zb = -raio + 2 * raio * i / n, -raio + 2 * raio * (i + 1) / n
                corda = math.sqrt(raio**2 - ((za + zb) / 2) ** 2)
                with self.agindo("porta0", "Porta", *giro):
                    self.p(f"{nome}{i}", -corda, y0, meio + za, corda, y1, meio + zb, mat)
            giro = ()

    def geladeira(self) -> None:
        """Duplex: freezer em cima (1/3) e geladeira embaixo, puxadores verticais."""
        w, d, base, topo, fr = self.w, self.d, self.base, self.topo, self.FRESTA
        self.p("rodape", -w + 30, -d, base, w - 30, d - 40, base + 40, self.sombra)
        branco = self.cena.material("interior-geladeira", "#F4F7F8", rugosidade=0.35)
        inverse = self.m.modelo == "inverse"  # freezer embaixo, em gaveta
        corte = base + (self.h * 0.36 if inverse else self.h * 2 / 3)
        self.oco("corpo", -w, -d, base + 40, w, d - 40, corte, e=40, dentro=branco)
        self.oco("corpo-2", -w, -d, corte, w, d - 40, topo, e=40, dentro=branco)
        za, zb = (corte, topo) if inverse else (base + 40, corte)  # a parte da comida
        vidro = self.cena.material("vidro", CORES_PADRAO["vidro"], vidro=True)
        comida = ("#D9A441", "#8FB56A", "#C2503D", "#F2EDE0", "#6E8FB5", "#B5764A")
        for k in range(1, 4):
            z = za + 40 + k * (zb - za - 80) / 4
            self.p(f"interna{k}", -w + 44, -d + 46, z, w - 44, d - 110, z + 6, vidro)
            for j in range(4):
                c = (k * 4 + j) % 6
                x, alto = -w + 80 + j * (2 * w - 200) / 3, 70 + 35 * ((j + k) % 3)
                self.p(f"comida{k}{j}", x, -d + 120, z + 6, x + 60 + 12 * (j % 2), -d + 200,
                       z + 6 + alto, self.cena.material(f"comida-{c}", comida[c], rugosidade=0.5),
                       chanfro=8)  # fmt: skip
        for i, (z0, z1) in enumerate(((base + 40 + fr, corte - fr), (corte + fr, topo - fr))):
            meio = (z0 + z1) / 2
            alto = min(300.0, (z1 - z0) / 2 - 40)
            if inverse and i == 0:
                with self.agindo("gaveta0", "Gaveta do freezer", corre(dy=2 * d * 0.55)):
                    self.p("folha0", -w + fr, d - 40, z0, w - fr, d, z1, chanfro=12)
                    self.p("puxador0", -w + 80, d, z1 - 75, w - 80, d + 35, z1 - 55, self.metal)
                    self.caixa_gaveta("gaveta0", -w + 44, w - 44, z0 + 45, z1, -d + 60, d - 40)
                continue
            if inverse:
                alto = (z1 - z0) * 0.6
            nome = "Porta do freezer" if not inverse and i == 1 else "Porta da geladeira"
            with self.agindo(f"porta{i}", nome, dobradica(-w, d, 1)):
                self.p(f"folha{i}", -w + fr, d - 40, z0, w - fr, d, z1, chanfro=12)
                self.p(f"puxador{i}", w - 70, d, meio - alto / 2, w - 50, d + 35, meio + alto / 2,
                       self.metal)  # fmt: skip

    def prateleiras(self) -> None:
        w, d, base, topo = self.w, self.d, self.base, self.topo
        e = 18.0
        self.p("fundo", -w, -d, base, w, -d + 6, topo)
        self.p("lateral-e", -w, -d, base, -w + e, d, topo, chanfro=2)
        self.p("lateral-d", w - e, -d, base, w, d, topo, chanfro=2)
        n = max(2, round(self.h / 350))
        for i in range(n + 1):
            z = base + i * (self.h - e) / n
            self.p(f"prateleira{i}", -w + e, -d + 6, z, w - e, d, z + e, chanfro=2)

    def bancada(self) -> None:
        """Bancada planejada: tampo (reto, ou os dois trechos do L), pernas/painéis e os
        módulos montados como planejados, trazidos para o referencial da bancada."""
        b = self.m.bancada
        assert b is not None
        base, topo = self.base, self.topo
        e = float(b.tampo.espessura.valor)
        try:
            calc = bancada.calcular(self.m)
        except planejado.ConstrucaoInvalidaError:  # não fecha: só o tampo (a checagem avisa)
            self.p("tampo", -self.w, -self.d, topo - e, self.w, self.d, topo, chanfro=3)
            return
        for t in calc.trechos:
            # trecho do braço vai só até a frente do trecho das costas (sem sobrepor o canto)
            x0, y0 = t.ponto(0, 0)
            x1, y1 = t.ponto(t.comprimento, t.profundidade)
            nome = "tampo" if t.nome == "costas" else "tampo-l"
            self.p(nome, min(x0, x1), min(y0, y1), topo - e, max(x0, x1), max(y0, y1), topo,
                   self.pedra(b.tampo.material), chanfro=3)  # fmt: skip
        mat_perna = self.metal if b.pernas == "metal" else self.mat
        for i, p in enumerate(calc.pernas):
            t = next(t for t in calc.trechos if t.nome == p.trecho)
            u, v = t.uv(p.x, p.y)
            if p.painel:
                cantos = (t.ponto(u - e / 2, v - p.comprimento / 2),
                          t.ponto(u + e / 2, v + p.comprimento / 2))  # fmt: skip
                material, chanfro = self.mat, 2.0
            else:
                meia = bancada.PERNA / 2
                cantos = (t.ponto(u - meia, v - meia), t.ponto(u + meia, v + meia))
                material, chanfro = mat_perna, (8.0 if b.pernas == "madeira" else 0.0)
            (xa, ya), (xb, yb) = cantos
            self.p(f"{'painel' if p.painel else 'perna'}{i}", min(xa, xb), min(ya, yb), base,
                   max(xa, xb), max(ya, yb), topo - e, material, chanfro)  # fmt: skip
        contagem: dict[str, int] = {}
        for mod in calc.modulos:
            f = _Feitio(self.cena, mod.movel, self.mat)
            f.base = base
            f.topo = base + f.h
            f.planejado()
            cos, sen = _COS_SEN[mod.rotacao_local]
            cx, cy = mod.centro_local
            prefixo = f"m{len(contagem)}-{len(self.pecas)}-"  # cada módulo com as ações dele

            def ponto(p: Vetor, k: tuple[float, ...] = (cos, sen, cx, cy)) -> Vetor:
                return (k[2] + p[0] * k[0] - p[1] * k[1], k[3] + p[0] * k[1] + p[1] * k[0], p[2])

            def vetor(v: Vetor, k: tuple[float, ...] = (cos, sen)) -> Vetor:
                return (v[0] * k[0] - v[1] * k[1], v[0] * k[1] + v[1] * k[0], v[2])

            self.acoes += [a.levar(prefixo + a.id, ponto, vetor) for a in f.acoes]
            for peca in f.pecas:
                ax0, ay0, z0, ax1, ay1, z1 = peca.caixa
                xs, ys = [], []
                for x, y in ((ax0, ay0), (ax1, ay1)):
                    xs.append(cx + x * cos - y * sen)
                    ys.append(cy + x * sen + y * cos)
                raiz = peca.nome.rstrip("0123456789")
                n = contagem.get(raiz, 0)
                contagem[raiz] = n + 1
                self.pecas.append(
                    Peca(
                        f"{raiz}{n}" if raiz != peca.nome or n else peca.nome,
                        (min(xs), min(ys), z0, max(xs), max(ys), z1),
                        peca.material,
                        peca.chanfro,
                        {**peca.extras, "acao": prefixo + peca.extras["acao"]}
                        if "acao" in peca.extras
                        else peca.extras,
                    )
                )

    def pedra(self, material: str) -> str:
        """Material do tampo: pedra polida, se for (pelo nome), ou o do próprio móvel."""
        cor = cor_da_pedra(material)
        if cor is None:
            return self.mat
        return self.cena.material(f"pedra-{cor[1:]}", cor, rugosidade=0.08)

    def coifa(self) -> None:
        """Aba fina embaixo, com o vidro preto do filtro, e o duto na parede até o alto."""
        w, d, base, topo = self.w, self.d, self.base, self.topo
        inox = self._mat("inox", rugosidade=0.25, metal=True)
        aba = min(cozinha_planejada.ABA_COIFA, self.h / 2)
        x0, y0, x1, y1 = cozinha_planejada.duto(self.m)
        self.p("coifa0", -w, -d, base, w, d, base + aba, inox, chanfro=6)
        self.p("filtro", -w + 50, -d + 50, base - 2, w - 50, d - 50, base + 2,
               self._mat("vidro_preto"))  # fmt: skip
        self.p("chamine0", x0, y0, base + aba, x1, y1, topo, inox, chanfro=4)

    def forno(self) -> None:
        """Forno ou micro-ondas de embutir: moldura de inox, vidro preto e puxador deitado."""
        w, d, base, topo = self.w, self.d, self.base, self.topo
        inox = self._mat("inox", rugosidade=0.25, metal=True)
        preto = self.cena.material("vidro_forno", CORES_PADRAO["vidro_preto"], rugosidade=0.08)
        self.oco("corpo", -w, -d, base, w, d - 20, topo, self.sombra, e=30)
        if self.h >= 500:  # forno: painel em cima, puxador e a porta embaixo
            for k in (1, 2):  # grades
                z = base + k * self.h * 0.27
                for j in range(7):
                    x = -w + 50 + j * (2 * w - 106) / 6
                    self.p(f"grade-forno{k}{j}", x, -d + 40, z, x + 6, d - 40, z + 6, self.metal)
            self.p("moldura", -w + 3, d - 20, topo - 100, w - 3, d, topo - 3, inox, chanfro=3)
            self.p("painel", -w + 35, d, topo - 95, w - 35, d + 3, topo - 25, preto)
            with self.agindo("porta0", "Forno", tomba(d, base + 3)):
                self.p("moldura0", -w + 3, d - 20, base + 3, w - 3, d, topo - 102, inox,
                       chanfro=3)  # fmt: skip
                self.p("visor", -w + 35, d, base + 35, w - 35, d + 3, topo - 130, preto)
                self.p("puxador0", -w + 60, d + 3, topo - 125, w - 60, d + 35, topo - 107,
                       self.metal)  # fmt: skip
            return
        self.p("moldura", w - 141, d - 20, base + 3, w - 3, d, topo - 3, inox, chanfro=3)
        self.p("painel", w - 135, d, base + 35, w - 35, d + 3, topo - 35, preto)
        prato = self.cena.material("vidro", CORES_PADRAO["vidro"], vidro=True)
        self.torno("prato-giratorio", (-60, 0, base + 34),
                   [(0, 0), (130, 0), (135, 6), (0, 6)], prato)  # fmt: skip
        with self.agindo("porta0", "Micro-ondas", dobradica(-w + 3, d, 1)):
            self.p("moldura0", -w + 3, d - 20, base + 3, w - 144, d, topo - 3, inox, chanfro=3)
            self.p("visor", -w + 35, d, base + 35, w - 175, d + 3, topo - 35, preto)

    def nicho_iluminado(self) -> None:
        """Coluna escura com nichos forrados de madeira e uma fita de LED no alto de cada um."""
        w, d, base, topo = self.w, self.d, self.base, self.topo
        forro = self.cena.material("nicho-madeira", "#B97A3E", rugosidade=0.5,
                                   textura="madeira", tabuas=False)  # fmt: skip
        led = self.cena.material("nicho-led", "#FFC987", rugosidade=0.4, emissao=9.0)
        e, f = cozinha_planejada.MOLDURA_NICHO, cozinha_planejada.FORRO_NICHO
        k = cozinha_planejada.FUNDO_NICHO
        self.p("fundo", -w, -d, base, w, -d + k, topo)
        self.p("lateral-e", -w, -d + k, base, -w + e, d, topo)
        self.p("lateral-d", w - e, -d + k, base, w, d, topo)
        vaos = cozinha_planejada.nichos_iluminados(self.m)
        for i, z in enumerate([0.0, *(v[3] for v in vaos)]):
            self.p(f"travessa{i}", -w + e, -d + k, base + z, w - e, d, base + z + e)
        for i, (x0, za, x1, zb) in enumerate(vaos):
            z0, z1 = base + za, base + zb
            self.p(f"nicho{i}", x0, -d + k, z0, x1, -d + k + f, z1, forro)
            self.p(f"forro{i}b", x0, -d + k + f, z0, x1, d - 4, z0 + f, forro)
            self.p(f"forro{i}t", x0, -d + k + f, z1 - f, x1, d - 4, z1, forro)
            self.p(f"forro{i}e", x0, -d + k + f, z0 + f, x0 + f, d - 4, z1 - f, forro)
            self.p(f"forro{i}d", x1 - f, -d + k + f, z0 + f, x1, d - 4, z1 - f, forro)
            with self.agindo("luz", "Luz dos nichos", tipo="luz", aberta=True, cor="#FFC987",
                             pontos=self._pontos_dos_nichos(vaos)):  # fmt: skip
                self.p(f"led{i}", x0 + 40, -d + k + 25, z1 - f - 8, x1 - 40, -d + k + 43, z1 - f,
                       led)  # fmt: skip

    def _pontos_dos_nichos(
        self, vaos: list[tuple[float, float, float, float]]
    ) -> tuple[Vetor, ...]:
        """Uma luz só, na frente do nicho do meio: várias pesam no visor."""
        x0, za, x1, zb = vaos[len(vaos) // 2]
        return (((x0 + x1) / 2, self.d - 40, self.base + (za + zb) / 2),)

    def forro_spots(self) -> None:
        """Caixa rebaixada no teto com uma fila de spots embutidos acesos."""
        self.p("caixa-forro", -self.w, -self.d, self.base, self.w, self.d, self.topo, chanfro=2)
        luz = self.cena.material("spot-luz", "#FFE2B8", rugosidade=0.4, emissao=14.0)
        for i, (x, y) in enumerate(cozinha_planejada.spots(self.m)):
            self.p(f"aro{i}", x - 48, y - 48, self.base - 3, x + 48, y + 48, self.base + 2,
                   self.metal, chanfro=2)  # fmt: skip
            with self.agindo("luz", "Spots", tipo="luz", aberta=True, cor="#FFE2B8",
                             pontos=((-self.w * 0.0, -self.d * 0.5, self.base - 60),
                                     (0.0, self.d * 0.5, self.base - 60))):  # fmt: skip
                self.p(f"spot{i}", x - 36, y - 36, self.base - 5, x + 36, y + 36, self.base, luz,
                       chanfro=2)  # fmt: skip

    def ripado(self) -> None:
        """Ripas de madeira sobre um fundo escuro fino, em pé na parede ou deitadas no teto."""
        w, d, base, topo = self.w, self.d, self.base, self.topo
        no_teto = self.h < 2 * d
        if no_teto:
            self.p("fundo", -w, -d, topo - 6, w, d, topo, self.sombra)
        else:
            self.p("fundo", -w, -d, base, w, -d + 6, topo, self.sombra)
        for i, (x0, y0, x1, y1) in enumerate(cozinha_planejada.ripas(self.m)):
            self.p(f"ripa{i}", x0, y0, base, x1, y1, topo, chanfro=2)

    def balcao(self) -> None:
        """Mureta com revestimento ondulado do lado da frente e o tampo de granito preto, que
        desce até o piso nas duas pontas."""
        w, d, base, topo = self.w, self.d, self.base, self.topo
        if cozinha_planejada.eh_bar(self.m):
            self._balcao_bar()
            return
        e = cozinha_planejada.PEDRA_BALCAO
        pedra = self.pedra("granito preto")
        x0, y0, x1, y1 = cozinha_planejada.mureta(self.m)
        onda = self.cena.material(f"{self.mat}-onda", self.cena.materiais[self.mat]["cor"],
                                  rugosidade=0.5, textura="ondas")  # fmt: skip
        portas = cozinha_planejada.portas_balcao(self.m)
        if portas:
            cor = ACABAMENTOS["madeira_clara"].cor
            madeira = self.cena.material(
                "balcao-portas", cor, rugosidade=0.5, textura="madeira", tabuas=False
            )
            self.p("rodape", x0, y0 + 40, base, x1, y1 - 20, base + 100, self.sombra)
            self.oco("corpo", x0, y0, base + 100, x1, y1 - 20, topo - e, frente=-1)
            z = (base + 100 + topo - e) / 2
            self.p("interna0", x0 + 18, y0 + 5, z, x1 - 18, y1 - 38, z + 18)
            for i, (xa, xb) in enumerate(portas):
                self.p(f"puxador{i}", xa + 2, y0 - 4, topo - e - 28, xb - 2, y0, topo - e,
                       self.sombra)  # fmt: skip
                # as portas olham para trás (-y): a dobradiça gira para o outro lado
                par = i % 2 == 0
                giro = dobradica(xa if par else xb, y0 - 18, -1 if par else 1)
                with self.agindo(f"porta{i}", "Porta", giro):
                    self.p(f"porta{i}", xa + 2, y0 - 18, base + 102, xb - 2, y0, topo - e - 30,
                           madeira, chanfro=2)  # fmt: skip
        else:
            self.p("corpo", x0, y0, base, x1, y1 - 20, topo - e)
        self.p("revestimento", x0, y1 - 20, base, x1, y1, topo - e, onda)
        self.p("tampo", -w, -d, topo - e, w, d, topo, pedra, chanfro=3)
        for lado, (xa, xb) in (("e", (-w, -w + e)), ("d", (w - e, w))):
            self.p(f"ponta-{lado}", xa, -d, base, xb, d, topo - e, pedra, chanfro=3)

    def _balcao_bar(self) -> None:
        """Balcão de refeições: base recuada com ripas em volta, sobre um soco claro, e o
        tampo grosso de granito preto em balanço para quem senta."""
        w, d, base, topo = self.w, self.d, self.base, self.topo
        z, soco, e = topo - cozinha_planejada.PEDRA_BAR, base + 80, cozinha_planejada.ESPESSURA_RIPA
        x0, y0, x1, y1 = cozinha_planejada.mureta(self.m)
        ripa = self.cena.material("balcao-ripas", CORES_MOVEIS["painel_ripado"], rugosidade=0.45,
                                  textura="madeira", tabuas=False)  # fmt: skip
        self.p("soco", x0 + 4, y0 + 4, base, x1 - 4, y1 - 4, soco)
        self.p("corpo", x0 + e, y0 + e, soco, x1 - e, y1 - e, z, self.sombra)
        for i, (xa, ya, xb, yb) in enumerate(cozinha_planejada.ripas_bar(self.m)):
            self.p(f"ripa{i}", xa, ya, soco, xb, yb, z, ripa, chanfro=2)
        self.p("tampo", -w, -d, z, w, d, topo, self.pedra("granito preto"), chanfro=5)

    def banqueta(self) -> None:
        """Banqueta alta: estrutura preta fina com apoio para os pés, assento estofado e
        encosto baixo de travessas."""
        w, d, base, topo = self.w, self.d, self.base, self.topo
        aco, t = self.metal_preto, 24.0
        assento = base + cozinha_planejada.ASSENTO_BANQUETA
        pano = self.cena.material("banqueta-assento", "#D9CCBA", rugosidade=0.9, textura="tecido")
        xs, ys = (-w + 10, w - 10 - t), (-d + 10, d - 10 - t)
        for i, (x, y) in enumerate((x, y) for y in ys for x in xs):
            self.p(f"pe{i}", x, y, base, x + t, y + t, topo if y == ys[0] else assento - 60, aco,
                   chanfro=8)  # fmt: skip
        pisa = base + 280
        for i, y in enumerate(ys):
            self.p(f"pe{4 + i}", xs[0] + t, y + 4, pisa, xs[1], y + t - 4, pisa + 18, aco)
        for i, x in enumerate(xs):
            self.p(f"pe{6 + i}", x + 4, ys[0] + t, pisa, x + t - 4, ys[1], pisa + 18, aco)
        self.p("assento", -w, -d + 36, assento - 62, w, d, assento, pano, chanfro=26)
        for i, z in enumerate((topo - 50, topo - 125, topo - 200)):
            nome = "encosto" if i == 0 else f"regua{i}"
            self.p(nome, xs[0] + t, ys[0] + 4, z, xs[1], ys[0] + t - 4, z + 40, aco, chanfro=4)

    def _cor(self, nome: str, cor: str, **extra: Any) -> str:
        return self.cena.material(f"lavanderia-{nome}", cor, **extra)

    def cestos(self) -> None:
        """Cestos de roupa vazados, ou organizadores baixos com toalhas dobradas (o da
        esquerda de quem olha, +x, leva os frascos de limpeza)."""
        d, base, topo = self.d, self.base, self.topo
        faixas = lavanderia.cestos(self.m)
        if lavanderia.eh_organizador(self.m):
            borda = base + self.h * 0.55
            tons = [
                self._cor(f"toalha{i}", c, rugosidade=0.95, textura="tecido")
                for i, c in enumerate(("#F7F5F0", "#EFE3D6", "#8FCFC3", "#D8B4C0"))
            ]
            frascos = [
                self._cor(f"frasco{i}", c, rugosidade=0.3)
                for i, c in enumerate(("#2F86C9", "#F4F4F2", "#6B5AA8"))
            ]
            n = 0
            for i, (x0, x1) in enumerate(faixas):
                if i == len(faixas) - 1:
                    lado = (x1 - x0) / 3
                    for j, cor in enumerate(frascos):
                        xa = x0 + j * lado + 6
                        xb, y = xa + lado - 12, d - 90 - (j % 2) * 70
                        self.p(f"frasco{j}", xa, y, base, xb, y + lado - 12, topo - 55, cor,
                               chanfro=16)  # fmt: skip
                        self.p(f"gatilho{j}", (xa + xb) / 2 - 8, y + 8, topo - 55,
                               (xa + xb) / 2 + 8, y + lado + 4, topo - 8, self.mat,
                               chanfro=4)  # fmt: skip
                    continue
                self.p(f"cesto{i}", x0, -d, base, x1, d, borda, chanfro=10)
                alto = (topo - borda) / 3
                for k in range(3):
                    z = borda + k * alto
                    self.p(f"toalha{n}", x0 + 14, -d + 20, z, x1 - 14, d - 14, z + alto - 2,
                           tons[(i + k // 2) % len(tons)], chanfro=8)  # fmt: skip
                    n += 1
            return
        for i, (x0, x1) in enumerate(faixas):
            self.p(f"cesto{i}", x0 + 10, -d + 10, base, x1 - 10, d - 10, topo - 25, chanfro=25)
            self.p(f"borda{i}", x0, -d, topo - 25, x1, d, topo, chanfro=10)
            self.p(f"dentro{i}", x0 + 22, -d + 22, topo, x1 - 22, d - 22, topo + 1, self.sombra)
            meio = (x0 + x1) / 2
            self.p(f"alca{i}", meio - 55, d - 11, topo - 75, meio + 55, d - 8, topo - 50,
                   self.sombra)  # fmt: skip
            colunas, linhas = 6, 5
            for c in range(colunas):
                for li in range(linhas):
                    x = x0 + 50 + c * (x1 - x0 - 100) / (colunas - 1)
                    z = base + 45 + li * (self.h - 180) / (linhas - 1)
                    self.p(f"furo{i}-{c}-{li}", x - 7, d - 11, z - 7, x + 7, d - 8, z + 7,
                           self.sombra)  # fmt: skip

    def varao(self) -> None:
        """Varão branco preso à parede nas pontas, com cabides vazios verde-água."""
        w, d, base, topo = self.w, self.d, self.base, self.topo
        z = topo - 60
        self.p("varao", -w, -14, z - 14, w, 14, z + 14, chanfro=13)
        for lado, x in (("e", -w), ("d", w - 20)):
            self.p(f"mao-{lado}", x, -d, z - 25, x + 20, 20, z + 25, chanfro=4)
        verde = self._cor("cabide", "#8FD3C6", rugosidade=0.45)
        ombro, baixo, e, degraus = z - 70, base + 20, 5.0, 6
        n = 0
        for x in lavanderia.cabides(self.m):
            barras = [(-e, e, ombro, z + 26), (-d, d, baixo, baixo + 10)]
            for k in range(degraus):  # os dois ombros, em degraus miúdos
                y0, y1 = d * k / degraus, d * (k + 1) / degraus
                z1 = ombro - (ombro - baixo) * k / degraus + 8
                z0 = ombro - (ombro - baixo) * (k + 1) / degraus
                barras += [(y0, y1, z0, z1), (-y1, -y0, z0, z1)]
            for ya, yb, za, zb in barras:
                self.p(f"cabide{n}", x - e, ya, za, x + e, yb, zb, verde, chanfro=2)
                n += 1

    def quadros(self) -> None:
        """Quadros de moldura clara com "letreiro" (linhas) e blocos verde-água."""
        d, base, topo = self.d, self.base, self.topo
        papel = self._cor("papel", "#FBFAF7", rugosidade=0.9)
        tinta = self._cor("letras", "#4A4F52", rugosidade=0.9)
        verde = self._cor("arte", "#7CC4B6", rugosidade=0.9)
        for i, (x0, x1) in enumerate(lavanderia.quadros(self.m)):
            self.p(f"moldura{i}", x0, -d, base, x1, d - 3, topo, chanfro=3)
            self.p(f"papel{i}", x0 + 18, d - 3, base + 18, x1 - 18, d - 2, topo - 18, papel)
            larg, alt = x1 - x0 - 90, self.h - 110
            for k in range(4):
                meia = larg / 2 * (1.0, 0.7, 0.9, 0.6)[(k + i) % 4]
                meio, z = (x0 + x1) / 2, topo - 60 - k * alt / 4
                self.p(f"letras{i}-{k}", meio - meia, d - 2, z - alt / 4 * 0.5, meio + meia, d - 1,
                       z, verde if (i + k) % 3 == 0 else tinta)  # fmt: skip

    def _nichos_abertos(self, calc: planejado.Planejado) -> None:
        """Móvel sem porta nem gaveta: oco de verdade, com as chapas na espessura delas e o
        fundo lá atrás."""
        w, d, base = self.w, self.d, self.base
        nomes = {"lateral": "chapa", "base": "chapa", "tampo": "chapa", "divisoria": "chapa"}
        contagem: dict[str, int] = {}
        for r in calc.layout:
            nome = nomes.get(r.tipo, r.tipo)
            i = contagem.get(nome, 0)
            contagem[nome] = i + 1
            x0, x1 = w - r.x - r.largura, w - r.x
            z0, z1 = base + r.y, base + r.y + r.altura
            if r.tipo in ("nicho", "cabideiro"):
                self.p(f"nicho{i}", x0, -d, z0, x1, -d + 8, z1)
            elif r.tipo == "rodape":
                self.p("rodape", x0, -d, z0, x1, d - 50, z1, self.sombra)
            else:
                self.p(f"{nome}{i}", x0, -d, z0, x1, d - (4 if r.tipo == "prateleira" else 0), z1)

    def _caixa_oca(self, calc: planejado.Planejado) -> None:
        """Só as chapas da caixa: os vãos sem porta aparecem abertos até o fundo."""
        w, d, base = self.w, self.d, self.base
        estrutura = [r for r in calc.layout if r.tipo in ("lateral", "base", "tampo", "divisoria")]
        for i, r in enumerate(estrutura):
            x1 = w - r.x
            self.p(f"chapa{i}", x1 - r.largura, -d, base + r.y, x1, d - 20, base + r.y + r.altura)
        for r in calc.layout:
            if r.tipo == "rodape":
                self.p("rodape", w - r.x - r.largura, -d, base, w - r.x, d - 50, base + r.altura,
                       self.sombra)  # fmt: skip
        self._pes_planejado(calc)

    def _pes_planejado(self, calc: planejado.Planejado) -> None:
        """Pés na frente e no fundo, com a travessa fina que une os da frente."""
        w, d, base = self.w, self.d, self.base
        pes = [r for r in calc.layout if r.tipo == "pe"]
        for i, r in enumerate(pes):
            x1 = w - r.x
            for j, y in enumerate((-d, d - 20 - r.largura)):
                self.p(f"pe{2 * i + j}", x1 - r.largura, y, base, x1, y + r.largura,
                       base + r.altura, self.metal_preto)  # fmt: skip
        if pes:
            z, y, n = base + pes[0].altura, d - 45, 2 * len(pes)
            self.p(f"pe{n}", -w, y, z - 20, w, y + 25, z, self.metal_preto)

    def planejado(self) -> None:
        """Móvel montado por dentro: caixa, portas, frentes de gaveta (com puxador) e, nos
        vãos sem porta, o fundo escuro dos nichos e as prateleiras à vista.

        A vista de frente do cálculo tem ``u`` da esquerda para a direita **de quem olha
        de frente**; no referencial do móvel a frente é +y, então a esquerda de quem olha
        é +x: ``x = w - u`` (sem isso o móvel sairia espelhado em relação ao desenho)."""
        w, d, base, topo = self.w, self.d, self.base, self.topo
        try:
            calc = planejado.calcular(self.m)
        except planejado.ConstrucaoInvalidaError:
            calc = None
        if calc is not None and not any(r.tipo in ("porta", "gaveta") for r in calc.layout):
            self._nichos_abertos(calc)
            return
        if calc is None:
            self.p("caixa", -w, -d, base, w, d - 20, topo, chanfro=4)
            self.p("frente", -w, d - 20, base, w, d, topo, chanfro=3)
            return

        def faixa(u: float, largura: float) -> tuple[float, float]:
            """Trecho [u, u + largura] da vista de frente → (x0, x1) do móvel."""
            return w - u - largura, w - u

        portas = [r for r in calc.layout if r.tipo == "porta"]

        def coberto(r: Any) -> bool:  # atrás de uma porta (fica dentro da folha)
            cx, cy = r.x + r.largura / 2, r.y + r.altura / 2
            return any(p.x <= cx <= p.x + p.largura and p.y <= cy <= p.y + p.altura for p in portas)

        self._caixa_oca(calc)
        for i, r in enumerate(calc.layout):  # costas atrás das gavetas
            if r.tipo == "gaveta":
                x0, x1 = faixa(r.x, r.largura)
                self.p(f"costas{i}", x0, -d, base + r.y, x1, -d + 6, base + r.y + r.altura)

        n_pux = 0

        def puxador(u: float, z: float, comprido: float, deitado: bool) -> None:
            nonlocal n_pux
            self.puxador(f"puxador{n_pux}", w - u, d, z, comprido, deitado)
            n_pux += 1

        cava = self.m.puxador == "cava"

        def recorte(x0: float, x1: float, z: float) -> None:
            """Cava na folha inteira: a linha escura no topo (ou embaixo, no aéreo)."""
            nonlocal n_pux
            self.p(f"puxador{n_pux}", x0, d - 2, z, x1, d + 1, z + 14, self.sombra)
            n_pux += 1

        for i, r in enumerate(portas):  # folhas um pouco afastadas: mostram as divisões
            x0, x1 = faixa(r.x + 2, r.largura - 4)
            z0, z1 = base + r.y + 2, base + r.y + r.altura - 2
            # pares abrem do meio: puxador do lado de dentro do par (de quem olha)
            u = r.x + r.largura - 50 if i % 2 == 0 else r.x + 50
            giro = dobradica(x1, d, -1) if i % 2 == 0 else dobradica(x0, d, 1)
            with self.agindo(f"porta{i}", "Porta", giro):
                self.p(f"porta{i}", x0, d - 20, z0, x1, d, z1, chanfro=3)
                if cava:
                    recorte(x0, x1, z0 if base >= 1000 else z1 - 14)  # aéreo: abre por baixo
                else:
                    puxador(u, (z0 + z1) / 2, min(240.0, (z1 - z0) * 0.4), deitado=False)
            # o visor esconde junto com as folhas (editar em detalhe, "esconder as portas")
            ultima = self.pecas[-1]
            self.pecas[-1] = replace(ultima, extras={**ultima.extras, "da_porta": "1"})
        # o que fica atrás de uma porta sai de verdade, dentro da caixa: aparece com a porta
        # aberta ou quando o editar em detalhe esconde as portas
        atras = {"atras_da_porta": "1"}
        for i, r in enumerate(x for x in calc.layout if x.tipo == "gaveta"):
            x0, x1 = faixa(r.x + 2, r.largura - 4)
            z0, z1 = base + r.y + 2, base + r.y + r.altura - 2
            interna = coberto(r)  # atrás da porta: recuada e sem puxador
            frente = d - 26 if interna else d
            with self.agindo(f"gaveta{i}", "Gaveta", corre(dy=2 * d * 0.65)):
                self.p(f"gaveta{i}", x0, frente - 20, z0, x1, frente, z1, chanfro=3,
                       extras=atras if interna else None)  # fmt: skip
                self.caixa_gaveta(f"gaveta{i}", x0, x1, z0, z1, -d + 25, frente - 20)
                if interna:
                    continue
                if cava:
                    recorte(x0, x1, z1 - 14)
                    continue
                puxador(r.x + r.largura / 2, z1 - min(60.0, (z1 - z0) / 3),
                        min(160.0, (x1 - x0) * 0.4), deitado=True)  # fmt: skip
        for i, r in enumerate(x for x in calc.layout if x.tipo in ("nicho", "cabideiro")):
            x0, x1 = faixa(r.x, r.largura)
            z0 = base + r.y
            if not coberto(r):  # oco de verdade: o fundo fica lá atrás
                self.p(f"nicho{i}", x0, -d, z0, x1, -d + 8, z0 + r.altura)
                continue
            self.p(f"nicho{i}", x0, -d, z0, x1, -d + 8, z0 + r.altura, extras=atras)
            if r.tipo == "cabideiro":
                self.roupas(f"cabide-{i}", x0, x1, z0 + r.altura - 50, r.altura - 120)
        for i, r in enumerate(x for x in calc.layout if x.tipo == "prateleira"):
            x0, x1 = faixa(r.x, r.largura)
            z0 = base + r.y
            self.p(f"prateleira{i}", x0, -d, z0, x1, d - 24, z0 + r.altura,
                   extras=atras if coberto(r) else None)  # fmt: skip


def montar_cena(
    carregado: ProjetoCarregado,
    comodo: str,
    variacao: str | None = None,
    largura: int = 1600,
    altura: int = 1000,
    amostras: int = 96,
    vistas: tuple[str, ...] = ("perspectiva", "superior"),
    decorar: bool = False,
) -> dict[str, Any]:
    """Cena do cômodo em JSON, pronta para o ``bpy_cena.py``.

    ``variacao``: nome de um arquivo em ``variacoes/<comodo>/``; ``None`` = cores padrão.
    ``vistas``: quais câmeras renderizar (ver :func:`vistas_do_comodo`).
    ``decorar``: cortina, tapete, quadros, planta e abajur só na foto (ver ``decoracao``).
    """
    pav = carregado.projeto.pavimento_do_comodo(comodo)
    if pav is None:
        raise KeyError(f"cômodo '{comodo}' não existe no projeto")
    c = pav.comodo(comodo)
    assert c is not None
    var = None
    if variacao is not None:
        var = carregado.variacoes.get(comodo, {}).get(variacao)
        if var is None:
            disponiveis = ", ".join(sorted(carregado.variacoes.get(comodo, {}))) or "nenhuma"
            raise KeyError(f"variação '{variacao}' não existe para '{comodo}' ({disponiveis})")
    cena = _Cena(carregado, pav, c, var, decorar=decorar)
    cena.piso_teto()
    cena.pilares()
    cena.paredes()
    cena.escadas_()
    cena.vigas_e_lajes()
    cena.revestimentos_()
    cena.rodape()
    cena.moveis_()
    cena.chuveiros()
    cena.luminarias()
    if decorar:
        cena.decoracao = decoracao.decorar(cena)
    luzes_vizinhos: list[dict[str, Any]] = []
    if vistas:  # foto (a cena da tela, sem vistas, fica só com o cômodo)
        luzes_vizinhos = arredores.vizinhos(cena, carregado, longe="integrada" in vistas)
        arredores.exterior(cena, casa=carregado.projeto.imovel.tipo == "casa")
    estimadas = carregado.estimadas(comodo)
    cameras = cena.cameras(vistas)
    for cam in cameras:
        if cam["nome"] == "superior":
            cena.cortar_paredes_da_frente(
                cam, [v["nome"] for v in cameras if v["nome"] != "superior"]
            )
    return {
        "versao": VERSAO_CENA,
        "comodo": comodo,
        "variacao": variacao or "base",
        "prismas": cena.prismas,
        "caixas": cena.caixas,
        "malhas": cena.malhas,
        "acoes": cena.acoes,
        "materiais": cena.materiais,
        "cameras": cameras,
        "luzes": cena.luzes() + luzes_vizinhos,
        "aviso": f"{AVISO_OBRA} · {len(estimadas)} medida(s) estimada(s)" if estimadas else None,
        "saida": {"largura": largura, "altura": altura, "amostras": amostras},
    }


def _cena_do_comodo(carregado: ProjetoCarregado, comodo: str) -> _Cena:
    pav = carregado.projeto.pavimento_do_comodo(comodo)
    if pav is None:
        raise KeyError(f"cômodo '{comodo}' não existe no projeto")
    c = pav.comodo(comodo)
    assert c is not None
    return _Cena(carregado, pav, c, None)


def vistas_do_comodo(carregado: ProjetoCarregado, comodo: str) -> list[dict[str, str]]:
    """Vistas disponíveis (nome e título) para a tela oferecer."""
    disponiveis = _cena_do_comodo(carregado, comodo).cameras_disponiveis()
    return [{"nome": n, "titulo": v["titulo"]} for n, v in disponiveis.items()]


# ---------------------------------------------------------------- pavimento inteiro

VISTAS_PAVIMENTO: tuple[str, ...] = ("perspectiva", "superior")
"""Vistas do pavimento: de cima (planta 3D) e em perspectiva aérea, as duas sem teto."""
ARQUIVO_PAVIMENTO = "_geral"
"""Pasta das saídas do pavimento (CLAUDE.md §5.5): ``out/<projeto>/<pavimento>/_geral/``."""


def _pavimento(carregado: ProjetoCarregado, pavimento: str) -> Pavimento:
    pav = next((p for p in carregado.projeto.pavimentos if p.id == pavimento), None)
    if pav is None:
        disponiveis = ", ".join(p.id for p in carregado.projeto.pavimentos) or "nenhum"
        raise KeyError(f"pavimento '{pavimento}' não existe no projeto ({disponiveis})")
    return pav


def _cameras_pavimento(contorno: BaseGeometry, proporcao: float) -> dict[str, dict[str, Any]]:
    """``proporcao``: largura / altura do quadro (a escala ortográfica vale na largura)."""
    x0, y0, x1, y1 = contorno.bounds
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    maior = max(x1 - x0, y1 - y0)
    # cabe na largura e na altura, com folga para a faixa do aviso no rodapé
    escala = max((x1 - x0) * 1.12, (y1 - y0) * 1.25 * proporcao)
    return {
        # vista aérea pelo canto de baixo à esquerda da planta, como uma maquete na mesa
        "perspectiva": {
            "nome": "perspectiva",
            "titulo": "Perspectiva aérea",
            "tipo": "perspectiva",
            "posicao": [
                round(cx - maior * 0.6, 1),
                round(cy - maior * 1.1, 1),
                round(maior * 1.2, 1),
            ],
            "alvo": [round(cx, 1), round(cy, 1), 0],
            "lente": 24,
        },
        "superior": {
            "nome": "superior",
            "titulo": "De cima",
            "tipo": "ortografica",
            "posicao": [round(cx, 1), round(cy - 1, 1), round(maior * 2.2, 1)],
            "alvo": [round(cx, 1), round(cy, 1), 0],
            "escala": round(escala, 1),
        },
    }


def montar_cena_casa(carregado: ProjetoCarregado) -> dict[str, Any]:
    """Os andares empilhados (só prismas, caixas e materiais, para o visor ao vivo): a cena
    de cada pavimento com cômodos, subida até a cota do piso dele. Cada peça leva
    ``extras.pavimento`` (o visor esconde os andares de cima) e a ordem dos andares, de
    baixo para cima, vai em ``andares``."""
    prismas: list[dict[str, Any]] = []
    caixas: list[dict[str, Any]] = []
    malhas: list[dict[str, Any]] = []
    materiais: dict[str, dict[str, Any]] = {}
    acoes: list[dict[str, Any]] = []
    andares: list[str] = []
    aviso: str | None = None
    com_comodos = sorted(
        (p for p in carregado.projeto.pavimentos if p.comodos), key=lambda p: p.cota_piso.valor
    )
    for k, pav in enumerate(com_comodos):

        def no_andar(peca: dict[str, Any], andar: str = pav.id) -> dict[str, Any]:
            extras = {**peca.get("extras", {}), "pavimento": andar}
            if "acao" in extras:  # dois andares podem ter uma "p1" cada
                extras["acao"] = f"{andar}/{extras['acao']}"
            return extras

        cena = montar_cena_pavimento(carregado, pav.id, vistas=())
        z = float(pav.cota_piso.valor)
        tem_cima = k + 1 < len(com_comodos)
        for p in cena["prismas"]:
            z1 = p["z1"] + z
            if tem_cima and p["nome"].startswith("laje-"):
                z1 -= 20  # os 2 cm de cima são o piso (acabamento) do andar de cima
            prismas.append({**p, "z0": p["z0"] + z, "z1": z1,
                            "extras": no_andar(p)})  # fmt: skip
        for c in cena["caixas"]:
            x, y, cz = c["centro"]
            caixas.append({**c, "centro": [x, y, round(cz + z, 1)],
                           "extras": no_andar(c)})  # fmt: skip
        for m in cena["malhas"]:
            subidos = [[x, y, round(vz + z, 1)] for x, y, vz in m["vertices"]]
            malhas.append({**m, "vertices": subidos,
                           "extras": no_andar(m)})  # fmt: skip
        for a in cena["acoes"]:
            acoes.append({
                **a,
                "id": f"{pav.id}/{a['id']}",
                "movimentos": [{**v, "pivo": [*v["pivo"][:2], v["pivo"][2] + z]}
                               for v in a["movimentos"]],
                "pontos": [[x, y, pz + z] for x, y, pz in a["pontos"]],
                "ate": a["ate"] + z,
                "extras": {**a["extras"], "pavimento": pav.id},
            })  # fmt: skip
        materiais.update(cena["materiais"])
        andares.append(pav.id)
        aviso = aviso or cena.get("aviso")
    return {"versao": VERSAO_CENA, "prismas": prismas, "caixas": caixas, "malhas": malhas,
            "acoes": acoes, "materiais": materiais, "andares": andares, "aviso": aviso}  # fmt: skip


def montar_cena_pavimento(
    carregado: ProjetoCarregado,
    pavimento: str,
    largura: int = 1600,
    altura: int = 1000,
    amostras: int = 96,
    vistas: tuple[str, ...] = VISTAS_PAVIMENTO,
) -> dict[str, Any]:
    """Cena do pavimento inteiro em JSON, pronta para o ``bpy_cena.py``.

    Todos os cômodos com piso, rodapé, móveis e luminárias; cada parede sai uma vez
    só (a do vizinho não se repete); teto e luminárias somem nas duas vistas (corte
    no teto, CLAUDE.md §5.6) e vão marcados no .glb para o visor esconder. Cores
    padrão: as variações são por cômodo.
    """
    pav = _pavimento(carregado, pavimento)
    if not pav.comodos:
        raise ValueError(f"pavimento '{pavimento}' não tem cômodos")
    prismas: list[dict[str, Any]] = []
    caixas: list[dict[str, Any]] = []
    malhas: list[dict[str, Any]] = []
    materiais: dict[str, dict[str, Any]] = {}
    acoes: list[dict[str, Any]] = []
    ocupado: BaseGeometry = Polygon()
    feitas: set[str] = set()
    portas_feitas: set[str] = set()
    luzes: list[dict[str, Any]] = []
    cenas: list[_Cena] = []
    for comodo in pav.comodos:
        cena = _Cena(carregado, pav, comodo, None, no_pavimento=True)
        # tudo no mesmo acervo: listas, materiais e paredes já feitas
        cena.prismas, cena.caixas, cena.materiais = prismas, caixas, materiais
        cena.malhas = malhas
        cena.acoes = acoes
        cena.ocupado, cena.paredes_feitas = ocupado, feitas
        cena.portas_feitas = portas_feitas
        cena.piso_teto()
        if not cenas:
            cena.pilares()  # uma vez só, para o pavimento inteiro
        cena.paredes()
        ocupado = cena.ocupado
        cena.revestimentos_()
        cena.rodape()
        cena.moveis_()
        cena.chuveiros()
        cena.luminarias()
        luzes.append(cena.luzes()[0])  # a luz de teto de cada cômodo
        cenas.append(cena)
    soltas = [p.id for p in pav.paredes if p.id not in feitas]
    if soltas:  # paredes que nenhum cômodo usa (muro, mureta): saem também
        cenas[0].ocupado = ocupado
        cenas[0].paredes(soltas)
    cenas[0].escadas_()
    cenas[0].vigas_e_lajes()
    luzes.append({"tipo": "sol", "direcao": [0.45, 0.35, -0.82], "energia": 2.5})
    disponiveis = _cameras_pavimento(
        unary_union([geometria.corpo(p) for p in pav.paredes if geometria.comprimento(p) > 0]),
        largura / altura,
    )
    fora = [v for v in vistas if v not in disponiveis]
    if fora:
        raise KeyError(
            f"vista(s) {', '.join(fora)} não existem no pavimento ({', '.join(disponiveis)})"
        )
    estimadas = carregado.estimadas_pavimento(pavimento)
    return {
        "versao": VERSAO_CENA,
        "comodo": ARQUIVO_PAVIMENTO,
        "pavimento": pavimento,
        "modelo": pavimento,
        "variacao": "base",
        "prismas": prismas,
        "caixas": caixas,
        "malhas": malhas,
        "acoes": acoes,
        "materiais": materiais,
        "cameras": [disponiveis[v] for v in vistas],
        "luzes": luzes,
        "aviso": f"{AVISO_OBRA} · {len(estimadas)} medida(s) estimada(s)" if estimadas else None,
        "saida": {"largura": largura, "altura": altura, "amostras": amostras},
    }
