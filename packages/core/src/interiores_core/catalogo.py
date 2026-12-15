"""Catálogo de móveis: tipos, modelos com medidas padrão, lados de uso e símbolo.

As medidas do catálogo são **padrões de mercado** (mm). Ao entrar num projeto,
viram ``Medida`` com ``origem: "estimada"`` e uma ``obs`` dizendo de qual modelo
vieram, para o usuário ajustar depois (CLAUDE.md §4).

O catálogo é exportado em JSON (``schema/catalogo.json``) para o frontend montar
o editor de móveis. Tipo fora do catálogo continua aceito no projeto: é
desenhado como caixa genérica e usa só a frente.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

Lado = Literal["frente", "costas", "esquerda", "direita"]
"""Lados do móvel no referencial dele (rotação 0: costas em -y, frente em +y)."""


class Categoria(StrEnum):
    DORMIR = "dormir"
    GUARDAR = "guardar"
    SENTAR = "sentar"
    MESAS = "mesas"
    ELETRONICOS = "eletronicos"
    ESCRITORIO = "escritorio"
    COZINHA = "cozinha"
    BANHEIRO = "banheiro"
    AREA_SERVICO = "area_servico"
    SOB_MEDIDA = "sob_medida"
    ENFEITES = "enfeites"


class Simbolo(StrEnum):
    """Como o móvel é desenhado na planta."""

    CAMA = "cama"
    PORTAS = "portas"
    """Linha das portas na frente (guarda-roupa, armário)."""
    ASSENTO = "assento"
    """Encosto nas costas e braços nas laterais (sofá, poltrona)."""
    CADEIRA = "cadeira"
    TELA = "tela"
    GAVETAS = "gavetas"
    MESA = "mesa"
    PRATELEIRAS = "prateleiras"
    GENERICO = "generico"
    """Caixa com seta na frente."""
    PIA = "pia"
    """Gabinete com bancada, cuba e torneira."""
    FOGAO = "fogao"
    """Bocas em cima (e forno na frente, se for de piso)."""
    GELADEIRA = "geladeira"
    VASO = "vaso"
    """Bacia (arredondada na frente) e caixa acoplada atrás."""
    BOX = "box"
    """Área do chuveiro com o vidro na frente."""
    BELICHE = "beliche"
    """Duas camas empilhadas com escada."""
    CADEIRA_GIRATORIA = "cadeira_giratoria"
    """Cadeira de escritório: assento redondo e base em estrela."""
    MAQUINA = "maquina"
    """Máquina de lavar (abertura frontal redonda)."""
    MONITOR = "monitor"
    """Monitor de computador: tela fina sobre um pé (na mesa)."""
    NOTEBOOK = "notebook"
    """Notebook aberto: base com teclado e tampa com a tela atrás."""
    GABINETE = "gabinete"
    """Gabinete (torre) do computador, frente para +y."""
    TECLADO = "teclado"
    """Teclado com o mouse à direita."""
    BANCADA = "bancada"
    """Bancada/mesa planejada: tampo (reto ou em L), pernas e módulos embaixo."""
    AR_CONDICIONADO = "ar_condicionado"
    """Split (evaporadora) na parede: caixa arredondada com a aleta embaixo na frente."""
    VENTILADOR_TETO = "ventilador_teto"
    """Ventilador de teto: motor e quatro pás em cruz (projeção redonda)."""
    VENTILADOR = "ventilador"
    """Ventilador de coluna (no piso) ou de parede (no alto): cabeça redonda com grade."""
    CHURRASQUEIRA = "churrasqueira"
    """Churrasqueira de alvenaria: boca do fogo em U com grelha e a chaminé atrás."""
    COIFA = "coifa"
    """Coifa de parede: aba embaixo e o duto encostado na parede."""
    FORNO = "forno"
    """Forno ou micro-ondas de embutir: só a frente de vidro fica à vista."""
    RIPADO = "ripado"
    """Painel de ripas de madeira, na parede (em pé) ou no teto (deitado)."""
    BALCAO = "balcao"
    """Mureta revestida com tampo de pedra que desce nas pontas."""
    CESTOS = "cestos"
    """Fila de cestos de roupa, ou de organizadores com toalhas e produtos (prateleira)."""
    VARAO = "varao"
    """Varão na parede com cabides."""
    QUADROS = "quadros"
    """Fila de quadros na parede."""
    ENFEITE = "enfeite"
    """Louça, livros, vasos e peças de parede: contorno simples, sem nome por cima."""


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ModeloCatalogo(_Base):
    """Um modelo de um tipo de móvel, com as medidas padrão em mm."""

    id: str
    nome: str
    largura: int = Field(description="mm, ao longo do x local (de lado a lado).")
    profundidade: int = Field(description="mm, de costas a frente.")
    altura: int = Field(description="mm.")
    elevacao: int | None = Field(None, description="mm do piso até a base (TV na parede).")
    portas: Literal["abrir", "correr"] | None = None
    largura_porta: int | None = None
    polegadas: int | None = Field(None, description="Diagonal da tela (TV).")
    energia: Literal["gas", "eletrico"] | None = Field(
        None, description="Fogão: a gás pede ponto de gás e ventilação."
    )
    forma: Literal["arredondado", "redondo", "L"] | None = Field(
        None, description="Forma do móvel (mesa redonda...); sem valor = retângulo."
    )


class ItemCatalogo(_Base):
    """Um tipo de móvel."""

    tipo: str
    nome: str
    categoria: Categoria
    simbolo: Simbolo
    lados_uso: tuple[Lado, ...] = Field(
        description=(
            "Lados por onde o móvel é usado; a checagem de passagem exige que pelo menos "
            "um seja alcançável. Vazio: não precisa de acesso (ex.: TV na parede)."
        )
    )
    lugar: Literal["piso", "apoio", "parede"] = Field(
        "piso", description="Onde costuma ficar: no piso, em cima de um móvel ou na parede."
    )
    assento: bool = Field(False, description="Lugar de onde se assiste TV (sofá, cama...).")
    modelos: tuple[ModeloCatalogo, ...]
    modelo_padrao: str

    def modelo(self, id_: str | None = None) -> ModeloCatalogo | None:
        alvo = id_ or self.modelo_padrao
        return next((m for m in self.modelos if m.id == alvo), None)


def _m(id_: str, nome: str, larg: int, prof: int, alt: int, **extra: Any) -> ModeloCatalogo:
    return ModeloCatalogo(id=id_, nome=nome, largura=larg, profundidade=prof, altura=alt, **extra)


def _tv(pol: int, largura: int, altura: int) -> ModeloCatalogo:
    return _m(f"{pol}pol", f'{pol}"', largura, 80, altura, polegadas=pol, elevacao=1000)


def _enfeite(
    tipo: str, nome: str, lugar: Literal["apoio", "parede"], padrao: str, *modelos: ModeloCatalogo
) -> ItemCatalogo:
    return ItemCatalogo(
        tipo=tipo, nome=nome, categoria=Categoria.ENFEITES, simbolo=Simbolo.ENFEITE,
        lados_uso=(), lugar=lugar, modelos=modelos, modelo_padrao=padrao,
    )  # fmt: skip


_ITENS = (
    # ------------------------------------------------------------ dormir
    ItemCatalogo(
        tipo="cama",
        nome="Cama",
        categoria=Categoria.DORMIR,
        simbolo=Simbolo.CAMA,
        lados_uso=("esquerda", "direita", "frente"),
        assento=True,
        modelos=(
            _m("solteiro", "Solteiro (88 × 188)", 880, 1880, 550),
            _m("viuva", "Viúva (128 × 188)", 1280, 1880, 550),
            _m("casal", "Casal (138 × 188)", 1380, 1880, 550),
            _m("queen", "Queen (158 × 198)", 1580, 1980, 550),
            _m("king", "King (193 × 203)", 1930, 2030, 550),
        ),
        modelo_padrao="casal",
    ),
    ItemCatalogo(
        tipo="berco",
        nome="Berço",
        categoria=Categoria.DORMIR,
        simbolo=Simbolo.GENERICO,
        lados_uso=("frente",),
        modelos=(_m("padrao", "Padrão (70 × 130)", 700, 1300, 1000),),
        modelo_padrao="padrao",
    ),
    ItemCatalogo(
        tipo="criado_mudo",
        nome="Criado-mudo",
        categoria=Categoria.DORMIR,
        simbolo=Simbolo.GAVETAS,
        lados_uso=("frente",),
        modelos=(
            _m("padrao", "Padrão (45 × 40)", 450, 400, 550),
            _m("pequeno", "Pequeno (35 × 30)", 350, 300, 500),
        ),
        modelo_padrao="padrao",
    ),
    # ------------------------------------------------------------ guardar
    ItemCatalogo(
        tipo="guarda_roupa",
        nome="Guarda-roupa",
        categoria=Categoria.GUARDAR,
        simbolo=Simbolo.PORTAS,
        lados_uso=("frente",),
        modelos=(
            _m("2_portas", "2 portas de abrir", 900, 550, 2100, portas="abrir", largura_porta=450),
            _m("4_portas", "4 portas de abrir", 1600, 550, 2300, portas="abrir", largura_porta=400),
            _m("correr_2", "2 portas de correr", 1800, 600, 2300, portas="correr"),
            _m("correr_3", "3 portas de correr", 2400, 600, 2400, portas="correr"),
        ),
        modelo_padrao="correr_2",
    ),
    ItemCatalogo(
        tipo="armario",
        nome="Armário",
        categoria=Categoria.GUARDAR,
        simbolo=Simbolo.PORTAS,
        lados_uso=("frente",),
        modelos=(
            _m("baixo", "Baixo (80 × 40)", 800, 400, 850, portas="abrir", largura_porta=400),
            _m("alto", "Alto (80 × 40)", 800, 400, 1800, portas="abrir", largura_porta=400),
            _m(
                "aereo",
                "Aéreo (80 × 35)",
                800,
                350,
                700,
                portas="abrir",
                largura_porta=400,
                elevacao=1500,
            ),
        ),
        modelo_padrao="alto",
    ),
    ItemCatalogo(
        tipo="comoda",
        nome="Cômoda",
        categoria=Categoria.GUARDAR,
        simbolo=Simbolo.GAVETAS,
        lados_uso=("frente",),
        modelos=(_m("padrao", "Padrão (100 × 50)", 1000, 500, 900),),
        modelo_padrao="padrao",
    ),
    ItemCatalogo(
        tipo="estante",
        nome="Estante",
        categoria=Categoria.GUARDAR,
        simbolo=Simbolo.PRATELEIRAS,
        lados_uso=("frente",),
        modelos=(
            _m("padrao", "Padrão (90 × 35)", 900, 350, 1800),
            _m("baixa", "Baixa (90 × 35)", 900, 350, 900),
        ),
        modelo_padrao="padrao",
    ),
    ItemCatalogo(
        tipo="sapateira",
        nome="Sapateira",
        categoria=Categoria.GUARDAR,
        simbolo=Simbolo.PORTAS,
        lados_uso=("frente",),
        modelos=(
            _m("padrao", "Padrão (70 × 35)", 700, 350, 1000, portas="abrir", largura_porta=350),
        ),
        modelo_padrao="padrao",
    ),
    # ------------------------------------------------------------ sentar
    ItemCatalogo(
        tipo="sofa",
        nome="Sofá",
        categoria=Categoria.SENTAR,
        simbolo=Simbolo.ASSENTO,
        lados_uso=("frente",),
        assento=True,
        modelos=(
            _m("2_lugares", "2 lugares", 1600, 900, 850),
            _m("3_lugares", "3 lugares", 2100, 900, 850),
            _m("retratil", "Retrátil (fechado)", 2300, 1000, 950),
            _m("sofa_cama_3", "Sofá-cama 3 lugares, pontas esticadas", 2300, 1200, 900),
            _m("sofa_cama_3_aberto", "Sofá-cama 3 lugares, aberto como cama", 2300, 1700, 900),
            _m("canto", "De canto em L (260 × 160)", 2600, 1600, 850, forma="L"),
        ),
        modelo_padrao="3_lugares",
    ),
    ItemCatalogo(
        tipo="poltrona",
        nome="Poltrona",
        categoria=Categoria.SENTAR,
        simbolo=Simbolo.ASSENTO,
        lados_uso=("frente",),
        assento=True,
        modelos=(_m("padrao", "Padrão (80 × 80)", 800, 800, 900),),
        modelo_padrao="padrao",
    ),
    ItemCatalogo(
        tipo="cadeira",
        nome="Cadeira",
        categoria=Categoria.SENTAR,
        simbolo=Simbolo.CADEIRA,
        # como a de escritório: a frente fica virada para a mesa; puxa-se por trás ou pelo lado
        lados_uso=("costas", "esquerda", "direita"),
        modelos=(
            _m("padrao", "Padrão (45 × 50)", 450, 500, 900),
            _m("escritorio", "Escritório (65 × 65)", 650, 650, 1100),
            _m("estofada", "Estofada, encosto alto (48 × 56)", 480, 560, 960),
            _m("banqueta_alta", "Banqueta alta de balcão (42 × 45)", 420, 450, 1050),
        ),
        modelo_padrao="padrao",
    ),
    ItemCatalogo(
        tipo="banco",
        nome="Banco / puff",
        categoria=Categoria.SENTAR,
        simbolo=Simbolo.GENERICO,
        lados_uso=("frente",),
        modelos=(
            _m("puff", "Puff (40 × 40)", 400, 400, 450),
            _m("peseira", "Peseira (120 × 40)", 1200, 400, 450),
        ),
        modelo_padrao="puff",
    ),
    # ------------------------------------------------------------ mesas
    ItemCatalogo(
        tipo="mesa",
        nome="Mesa",
        categoria=Categoria.MESAS,
        simbolo=Simbolo.MESA,
        lados_uso=("frente", "costas", "esquerda", "direita"),
        modelos=(
            _m("4_lugares", "Jantar 4 lugares", 1200, 800, 750),
            _m("6_lugares", "Jantar 6 lugares", 1600, 900, 750),
            _m("redonda_4", "Jantar redonda 4 lugares (Ø 100)", 1000, 1000, 750, forma="redondo"),
            _m("redonda_6", "Jantar redonda 6 lugares (Ø 120)", 1200, 1200, 750, forma="redondo"),
            _m("centro", "Centro", 1000, 600, 400),
            _m("lateral", "Lateral (Ø 45)", 450, 450, 550, forma="redondo"),
        ),
        modelo_padrao="4_lugares",
    ),
    ItemCatalogo(
        tipo="escrivaninha",
        nome="Escrivaninha / mesa de escritório",
        categoria=Categoria.ESCRITORIO,
        simbolo=Simbolo.MESA,
        lados_uso=("frente",),
        modelos=(
            _m("padrao", "Padrão (120 × 60)", 1200, 600, 750),
            _m("compacta", "Compacta (90 × 45)", 900, 450, 750),
            _m("escritorio_140", "Escritório 140 × 70", 1400, 700, 750),
            _m("escritorio_160", "Escritório 160 × 80", 1600, 800, 750),
            _m("em_l", "Em L 150 × 150", 1500, 1500, 750, forma="L"),
        ),
        modelo_padrao="padrao",
    ),
    ItemCatalogo(
        tipo="penteadeira",
        nome="Penteadeira",
        categoria=Categoria.MESAS,
        simbolo=Simbolo.GAVETAS,
        lados_uso=("frente",),
        modelos=(_m("padrao", "Padrão (100 × 45)", 1000, 450, 780),),
        modelo_padrao="padrao",
    ),
    # ------------------------------------------------------------ eletrônicos
    ItemCatalogo(
        tipo="tv",
        nome="TV",
        categoria=Categoria.ELETRONICOS,
        simbolo=Simbolo.TELA,
        lados_uso=(),
        modelos=(
            _tv(32, 730, 430),
            _tv(43, 970, 570),
            _tv(50, 1120, 650),
            _tv(55, 1230, 710),
            _tv(65, 1450, 840),
        ),
        modelo_padrao="50pol",
    ),
    ItemCatalogo(
        tipo="rack",
        nome="Rack / painel",
        categoria=Categoria.ELETRONICOS,
        simbolo=Simbolo.GAVETAS,
        lados_uso=("frente",),
        modelos=(
            _m("padrao", "Padrão (180 × 40)", 1800, 400, 500),
            _m("pequeno", "Pequeno (120 × 35)", 1200, 350, 500),
            _m("tv_portas", "Planejado: portas e nicho (190 × 35)", 1900, 350, 500, portas="abrir"),
        ),
        modelo_padrao="padrao",
    ),
    # ------------------------------------------------------------ mais móveis
    ItemCatalogo(
        tipo="beliche",
        nome="Beliche",
        categoria=Categoria.DORMIR,
        simbolo=Simbolo.BELICHE,
        lados_uso=("esquerda", "direita", "frente"),
        modelos=(
            _m("solteiro", "Solteiro (colchão 78 × 188)", 900, 1950, 1600),
            _m("solteiro_88", "Solteiro largo (colchão 88 × 188)", 1000, 1950, 1600),
        ),
        modelo_padrao="solteiro",
    ),
    ItemCatalogo(
        tipo="aparador",
        nome="Aparador",
        categoria=Categoria.GUARDAR,
        simbolo=Simbolo.PORTAS,
        lados_uso=("frente",),
        modelos=(
            _m("120", "Aparador 120 × 40", 1200, 400, 800, portas="abrir", largura_porta=400),
            _m("160", "Buffet 160 × 45", 1600, 450, 800, portas="abrir", largura_porta=400),
            _m(
                "atras_sofa",
                "Baixo, para trás do sofá: nichos, portas e gavetas (230 × 35)",
                2300,
                350,
                650,
                portas="abrir",
            ),
        ),
        modelo_padrao="120",
    ),
    ItemCatalogo(
        tipo="painel_tv",
        nome="Painel de TV",
        categoria=Categoria.ELETRONICOS,
        simbolo=Simbolo.GENERICO,
        lados_uso=(),
        modelos=(
            _m("180", "Painel 180 × 140", 1800, 30, 1400, elevacao=400),
            _m("220", "Painel 220 × 160", 2200, 30, 1600, elevacao=300),
        ),
        modelo_padrao="180",
    ),
    ItemCatalogo(
        tipo="cadeira_escritorio",
        nome="Cadeira de escritório",
        categoria=Categoria.ESCRITORIO,
        simbolo=Simbolo.CADEIRA_GIRATORIA,
        lados_uso=("costas", "esquerda", "direita"),  # gira: a frente fica virada para a mesa
        modelos=(
            _m("padrao", "Giratória com rodízios", 620, 620, 1050),
            _m("presidente", "Presidente (encosto alto)", 700, 700, 1250),
        ),
        modelo_padrao="padrao",
    ),
    # ------------------------------------------------------------ escritório
    ItemCatalogo(
        tipo="monitor",
        nome="Monitor",
        categoria=Categoria.ESCRITORIO,
        simbolo=Simbolo.MONITOR,
        lados_uso=(),
        modelos=(
            _m("24pol", '24"', 540, 200, 420, polegadas=24, elevacao=750),
            _m("27pol", '27"', 615, 220, 460, polegadas=27, elevacao=750),
            _m("34pol", '34" ultrawide', 810, 230, 460, polegadas=34, elevacao=750),
        ),
        modelo_padrao="24pol",
    ),
    ItemCatalogo(
        tipo="notebook",
        nome="Notebook",
        categoria=Categoria.ESCRITORIO,
        simbolo=Simbolo.NOTEBOOK,
        lados_uso=(),
        modelos=(
            _m("14pol", '14" (aberto)', 325, 225, 230, polegadas=14, elevacao=750),
            _m("15pol", '15,6" (aberto)', 360, 250, 245, polegadas=15, elevacao=750),
        ),
        modelo_padrao="15pol",
    ),
    ItemCatalogo(
        tipo="computador",
        nome="Computador (gabinete)",
        categoria=Categoria.ESCRITORIO,
        simbolo=Simbolo.GABINETE,
        lados_uso=(),
        modelos=(
            _m("torre", "Torre média", 200, 450, 450),
            _m("mini", "Mini torre", 180, 380, 360),
            _m("gamer", "Torre grande (gamer)", 230, 480, 500),
        ),
        modelo_padrao="torre",
    ),
    ItemCatalogo(
        tipo="teclado",
        nome="Teclado e mouse",
        categoria=Categoria.ESCRITORIO,
        simbolo=Simbolo.TECLADO,
        lados_uso=(),
        modelos=(
            _m("completo", "Teclado completo + mouse", 580, 160, 35, elevacao=750),
            _m("compacto", "Teclado compacto + mouse", 450, 140, 35, elevacao=750),
        ),
        modelo_padrao="completo",
    ),
    ItemCatalogo(
        tipo="impressora",
        nome="Impressora",
        categoria=Categoria.ESCRITORIO,
        simbolo=Simbolo.GENERICO,
        lados_uso=("frente",),
        modelos=(
            _m("jato", "Jato de tinta / multifuncional", 450, 370, 220),
            _m("laser", "Laser", 400, 380, 280),
        ),
        modelo_padrao="jato",
    ),
    ItemCatalogo(
        tipo="puff",
        nome="Puff",
        categoria=Categoria.SENTAR,
        simbolo=Simbolo.GENERICO,
        lados_uso=(),
        modelos=(
            _m("quadrado", "Quadrado 45 × 45", 450, 450, 420),
            _m("redondo", "Redondo Ø 45", 450, 450, 420, forma="redondo"),
        ),
        modelo_padrao="quadrado",
    ),
    # ------------------------------------------------------------ área de serviço
    ItemCatalogo(
        tipo="maquina_lavar",
        nome="Máquina de lavar",
        categoria=Categoria.AREA_SERVICO,
        simbolo=Simbolo.MAQUINA,
        lados_uso=("frente",),
        modelos=(
            _m("frontal", "Frontal 11 kg (60 × 65)", 600, 650, 850),
            _m("superior", "Abertura em cima 12 kg (60 × 66)", 600, 660, 1000),
        ),
        modelo_padrao="frontal",
    ),
    ItemCatalogo(
        tipo="tanque",
        nome="Tanque",
        categoria=Categoria.AREA_SERVICO,
        simbolo=Simbolo.PIA,
        lados_uso=("frente",),
        modelos=(
            _m("louca", "Tanque de louça com coluna (55 × 45)", 550, 450, 850),
            _m("gabinete", "Tanque com gabinete (60 × 50)", 600, 500, 900),
        ),
        modelo_padrao="louca",
    ),
    ItemCatalogo(
        tipo="secadora",
        nome="Secadora de roupas",
        categoria=Categoria.AREA_SERVICO,
        simbolo=Simbolo.MAQUINA,
        lados_uso=("frente",),
        modelos=(
            _m("piso", "Secadora 10 kg no piso (60 × 60)", 600, 600, 850),
            _m("empilhada", "Secadora em cima da máquina (60 × 60)", 600, 600, 850, elevacao=850),
        ),
        modelo_padrao="piso",
    ),
    ItemCatalogo(
        tipo="cestos",
        nome="Cestos e organizadores",
        categoria=Categoria.AREA_SERVICO,
        simbolo=Simbolo.CESTOS,
        lados_uso=(),
        modelos=(
            _m("roupa", "3 cestos de roupa (110 × 42)", 1100, 420, 440, elevacao=80),
            _m("organizadores", "Organizadores com toalhas", 1100, 350, 200, elevacao=580),
        ),
        modelo_padrao="roupa",
    ),
    ItemCatalogo(
        tipo="varao",
        nome="Varão com cabides",
        categoria=Categoria.AREA_SERVICO,
        simbolo=Simbolo.VARAO,
        lados_uso=(),
        modelos=(_m("120", "Varão 120 cm na parede", 1200, 440, 320, elevacao=1950),),
        modelo_padrao="120",
    ),
    ItemCatalogo(
        tipo="quadros",
        nome="Quadros na parede",
        categoria=Categoria.SOB_MEDIDA,
        simbolo=Simbolo.QUADROS,
        lados_uso=(),
        modelos=(_m("trio", "Trio de quadros 28 × 40", 1100, 25, 400, elevacao=1400),),
        modelo_padrao="trio",
    ),
    ItemCatalogo(
        tipo="frontao",
        nome="Frontão de pedra",
        categoria=Categoria.SOB_MEDIDA,
        simbolo=Simbolo.GENERICO,
        lados_uso=(),
        modelos=(
            _m("20", "Granito bege 120 × 20 (na bancada)", 1200, 20, 200, elevacao=900),
            _m("preto", "Granito preto 120 × 10 (na bancada)", 1200, 20, 100, elevacao=900),
        ),
        modelo_padrao="20",
    ),
    # ------------------------------------------------------------ cozinha
    ItemCatalogo(
        tipo="pia",
        nome="Pia (gabinete com bancada e cuba)",
        categoria=Categoria.COZINHA,
        simbolo=Simbolo.PIA,
        lados_uso=("frente",),
        modelos=(
            _m("120", "Gabinete 120 × 55", 1200, 550, 900),
            _m("150", "Gabinete 150 × 55", 1500, 550, 900),
            _m("180", "Bancada 180 × 60", 1800, 600, 900),
            _m("cuba", "Cuba de embutir 80 × 45 (na bancada)", 800, 450, 10, elevacao=900),
        ),
        modelo_padrao="120",
    ),
    ItemCatalogo(
        tipo="fogao",
        nome="Fogão / cooktop",
        categoria=Categoria.COZINHA,
        simbolo=Simbolo.FOGAO,
        lados_uso=("frente",),
        modelos=(
            _m("4bocas", "Fogão 4 bocas a gás (55 × 60)", 550, 600, 850, energia="gas"),
            _m("5bocas", "Fogão 5 bocas a gás (75 × 60)", 750, 600, 850, energia="gas"),
            _m(
                "cooktop",
                "Cooktop de indução (60 × 52, na bancada)",
                600,
                520,
                60,
                elevacao=900,
                energia="eletrico",
            ),
        ),
        modelo_padrao="4bocas",
    ),
    ItemCatalogo(
        tipo="geladeira",
        nome="Geladeira",
        categoria=Categoria.COZINHA,
        simbolo=Simbolo.GELADEIRA,
        lados_uso=("frente",),
        modelos=(
            _m("duplex", "Duplex (70 × 72 × 180)", 700, 720, 1800),
            _m("frost", "Frost free (60 × 68 × 170)", 600, 680, 1700),
            _m("inverse", "Inverse (75 × 75 × 190)", 750, 750, 1900),
        ),
        modelo_padrao="duplex",
    ),
    ItemCatalogo(
        tipo="coifa",
        nome="Coifa de parede",
        categoria=Categoria.COZINHA,
        simbolo=Simbolo.COIFA,
        lados_uso=(),
        modelos=(
            # elevação + altura = 2,70 m: o duto vai até o teto (ajuste ao pé-direito)
            _m("60", "Coifa 60 cm, duto até o teto", 600, 480, 1100, elevacao=1600),
            _m("90", "Coifa 90 cm, duto até o teto", 900, 500, 1100, elevacao=1600),
        ),
        modelo_padrao="60",
    ),
    ItemCatalogo(
        tipo="forno",
        nome="Forno / micro-ondas de embutir",
        categoria=Categoria.COZINHA,
        simbolo=Simbolo.FORNO,
        lados_uso=("frente",),
        modelos=(
            _m("forno_60", "Forno elétrico de embutir (60 × 60)", 600, 560, 600, elevacao=700),
            _m("micro_60", "Micro-ondas de embutir (60 × 40)", 600, 560, 400, elevacao=1300),
        ),
        modelo_padrao="forno_60",
    ),
    ItemCatalogo(
        tipo="balcao",
        nome="Balcão divisório (mureta com tampo de pedra)",
        categoria=Categoria.COZINHA,
        simbolo=Simbolo.BALCAO,
        lados_uso=(),  # divide os ambientes: usa-se por qualquer lado
        modelos=(
            _m("200", "Balcão 200 × 35", 2000, 350, 1050),
            _m("280", "Balcão 280 × 35", 2800, 350, 1050),
            _m("bar_280", "Balcão de refeições 280 × 60, ripado e com beiral", 2800, 600, 1050),
            _m("armarios_170", "Balcão largo 170 × 60, com armários atrás", 1700, 600, 1050),
        ),
        modelo_padrao="200",
    ),
    ItemCatalogo(
        tipo="fechamento",
        nome="Painel lateral / fechamento",
        categoria=Categoria.SOB_MEDIDA,
        simbolo=Simbolo.GENERICO,
        lados_uso=(),  # chapa de acabamento: ninguém precisa chegar na frente dela
        modelos=(
            _m("lateral", "Lateral de torre (2 × 65 × 240)", 20, 650, 2400),
            _m("grafite", "Coluna grafite até o teto", 450, 215, 2700),
            _m("canto", "Fechamento de canto aéreo", 350, 350, 700, elevacao=1500),
        ),
        modelo_padrao="lateral",
    ),
    ItemCatalogo(
        tipo="painel_ripado",
        nome="Painel ripado",
        categoria=Categoria.SOB_MEDIDA,
        simbolo=Simbolo.RIPADO,
        lados_uso=(),
        modelos=(
            _m("parede", "De parede 50 × 270", 500, 40, 2700),
            _m("teto", "De teto 50 × 300", 500, 3000, 40, elevacao=2660),
        ),
        modelo_padrao="parede",
    ),
    ItemCatalogo(
        tipo="nicho_iluminado",
        nome="Coluna de nichos iluminados",
        categoria=Categoria.SOB_MEDIDA,
        simbolo=Simbolo.GENERICO,
        lados_uso=(),  # enfeite em cima do balcão: alcança-se por cima dele
        modelos=(_m("balcao", "Sobre o balcão 60 × 25 × 150", 600, 250, 1500, elevacao=1050),),
        modelo_padrao="balcao",
    ),
    ItemCatalogo(
        tipo="forro_spots",
        nome="Forro rebaixado com spots",
        categoria=Categoria.SOB_MEDIDA,
        simbolo=Simbolo.GENERICO,
        lados_uso=(),
        modelos=(_m("280", "Faixa 60 × 280, 15 cm de altura", 600, 2800, 150, elevacao=2550),),
        modelo_padrao="280",
    ),
    # ------------------------------------------------------------ banheiro
    ItemCatalogo(
        tipo="vaso",
        nome="Vaso sanitário",
        categoria=Categoria.BANHEIRO,
        simbolo=Simbolo.VASO,
        lados_uso=("frente",),
        modelos=(
            _m("acoplada", "Com caixa acoplada (37 × 65)", 370, 650, 780),
            _m("compacto", "Compacto (36 × 60)", 360, 600, 750),
            _m("suspenso", "Suspenso, caixa embutida (36 × 54)", 360, 540, 400),
        ),
        modelo_padrao="acoplada",
    ),
    ItemCatalogo(
        tipo="lavatorio",
        nome="Lavatório (gabinete com cuba)",
        categoria=Categoria.BANHEIRO,
        simbolo=Simbolo.PIA,
        lados_uso=("frente",),
        modelos=(
            _m("60", "Gabinete 60 × 45", 600, 450, 850),
            _m("80", "Gabinete 80 × 45", 800, 450, 850),
            _m("100", "Bancada 100 × 50", 1000, 500, 850),
        ),
        modelo_padrao="60",
    ),
    ItemCatalogo(
        tipo="box",
        nome="Box do chuveiro",
        categoria=Categoria.BANHEIRO,
        simbolo=Simbolo.BOX,
        lados_uso=("frente",),
        modelos=(
            _m("90x90", "90 × 90", 900, 900, 1900),
            _m("80x120", "120 × 80 (frontal)", 1200, 800, 1900),
            _m("90x140", "140 × 90 (frontal)", 1400, 900, 1900),
        ),
        modelo_padrao="80x120",
    ),
    ItemCatalogo(
        tipo="bancada",
        nome="Bancada / mesa planejada",
        categoria=Categoria.SOB_MEDIDA,
        simbolo=Simbolo.BANCADA,
        lados_uso=("frente",),
        modelos=(
            _m("reta", "Mesa reta 120 × 60 (só pernas)", 1200, 600, 750),
            _m("reta_gaveteiro", "Mesa reta 150 × 60 com gaveteiro", 1500, 600, 750),
            _m("l_gaveteiro", "Mesa em L 160 × 150 com gaveteiro", 1600, 1500, 750, forma="L"),
            _m("cozinha_reta", "Bancada de cozinha 200 × 60 com armários", 2000, 600, 900),
            _m("cozinha_l", "Bancada de cozinha em L 240 × 180", 2400, 1800, 900, forma="L"),
        ),
        modelo_padrao="reta_gaveteiro",
    ),
    ItemCatalogo(
        tipo="ar_condicionado",
        nome="Ar-condicionado (split)",
        categoria=Categoria.ELETRONICOS,
        simbolo=Simbolo.AR_CONDICIONADO,
        lados_uso=(),  # na parede, no alto: não precisa de passagem
        modelos=(
            _m("9000", "Split 9.000 BTU (80 × 20)", 800, 200, 290, elevacao=2050),
            _m("12000", "Split 12.000 BTU (85 × 21)", 850, 210, 295, elevacao=2050),
            _m("18000", "Split 18.000 BTU (100 × 22)", 1000, 220, 310, elevacao=2050),
            _m("24000", "Split 24.000 BTU (110 × 23)", 1100, 230, 330, elevacao=2000),
        ),
        modelo_padrao="12000",
    ),
    ItemCatalogo(
        tipo="ventilador_teto",
        nome="Ventilador de teto",
        categoria=Categoria.ELETRONICOS,
        simbolo=Simbolo.VENTILADOR_TETO,
        lados_uso=(),
        modelos=(
            # elevação + altura = 2,70 m (pé-direito padrão): ajuste se o teto for outro
            _m("130", "Pás de 130 cm", 1300, 1300, 450, elevacao=2250, forma="redondo"),
            _m("105", "Pás de 105 cm", 1050, 1050, 400, elevacao=2300, forma="redondo"),
        ),
        modelo_padrao="130",
    ),
    ItemCatalogo(
        tipo="ventilador",
        nome="Ventilador de coluna ou de parede",
        categoria=Categoria.ELETRONICOS,
        simbolo=Simbolo.VENTILADOR,
        lados_uso=(),
        modelos=(
            _m("coluna", "Coluna, 40 cm (pé no piso)", 450, 450, 1300),
            _m("parede", "Parede, 50 cm (preso no alto)", 520, 320, 520, elevacao=1900),
        ),
        modelo_padrao="coluna",
    ),
    ItemCatalogo(
        tipo="churrasqueira",
        nome="Churrasqueira de alvenaria",
        categoria=Categoria.COZINHA,
        simbolo=Simbolo.CHURRASQUEIRA,
        lados_uso=("frente",),
        modelos=(
            _m("alvenaria_80", "Alvenaria 80 × 60, coifa e chaminé", 800, 600, 2600),
            _m("alvenaria_100", "Alvenaria 100 × 65, coifa e chaminé", 1000, 650, 2600),
            _m("alvenaria_120", "Alvenaria 120 × 70, coifa e chaminé", 1200, 700, 2600),
            _m("revestida_100", "Torre reta em porcelanato grafite 100 × 65", 1000, 650, 2700),
        ),
        modelo_padrao="alvenaria_100",
    ),
    # ------------------------------------------------------------ enfeites
    _enfeite(
        "taca",
        "Taças e copos",
        "apoio",
        "vinho",
        _m("vinho", "Taça de vinho (1)", 85, 85, 220),
        _m("jogo_vinho", "4 taças de vinho em fila", 380, 85, 220),
        _m("espumante", "Taça de espumante (1)", 65, 65, 240),
        _m("copo", "Copo baixo (1)", 80, 80, 95),
    ),
    _enfeite(
        "prato",
        "Pratos",
        "apoio",
        "jantar",
        _m("jantar", "Prato raso com sobremesa em cima", 270, 270, 35),
        _m("pilha", "Pilha de 6 pratos", 270, 270, 85),
        _m("tigela", "Tigela / fruteira", 280, 280, 100),
    ),
    _enfeite(
        "talheres",
        "Talheres",
        "apoio",
        "jogo",
        _m("jogo", "Garfo, faca e colher", 130, 215, 8),
        _m("porta_talheres", "Porta-talheres com talheres", 120, 120, 260),
    ),
    _enfeite(
        "lugar_posto",
        "Lugar posto à mesa",
        "apoio",
        "completo",
        _m("completo", "Prato, talheres e taça", 460, 330, 220),
    ),
    _enfeite(
        "livros",
        "Livros",
        "apoio",
        "em_pe",
        _m("em_pe", "Fila em pé (30 cm)", 300, 160, 235),
        _m("pilha", "Pilha deitada", 240, 170, 120),
    ),
    _enfeite(
        "vaso_decorativo",
        "Vasos",
        "apoio",
        "classico",
        _m("classico", "Vaso bojudo", 180, 180, 280),
        _m("garrafa", "Vaso garrafa", 110, 110, 340),
        _m("flores", "Vaso com flores", 240, 240, 420),
        _m("folhagem", "Vaso com folhagem", 320, 320, 420),
        _m("piso", "Vaso alto de piso", 350, 350, 800),
    ),
    _enfeite(
        "escultura",
        "Esculturas",
        "apoio",
        "argola",
        _m("argola", "Argola sobre base", 200, 70, 240),
        _m("esferas", "Trio de esferas", 260, 110, 110),
    ),
    _enfeite(
        "vela",
        "Velas",
        "apoio",
        "trio",
        _m("trio", "Trio de velas", 270, 80, 200),
    ),
    _enfeite(
        "porta_retrato",
        "Porta-retrato",
        "apoio",
        "15x20",
        _m("15x20", "Foto 15 × 20", 180, 50, 230),
    ),
    _enfeite(
        "quadro",
        "Quadro",
        "parede",
        "60x80",
        _m("60x80", "Em pé 60 × 80", 600, 30, 800, elevacao=1200),
        _m("40x50", "Em pé 40 × 50", 400, 30, 500, elevacao=1350),
        _m("120x80", "Deitado 120 × 80", 1200, 30, 800, elevacao=1200),
    ),
    _enfeite(
        "espelho",
        "Espelho",
        "parede",
        "redondo_60",
        _m("redondo_60", "Redondo 60", 600, 30, 600, elevacao=1250),
        _m("retangular", "Retangular 60 × 120", 600, 30, 1200, elevacao=700),
    ),
    _enfeite(
        "relogio_parede",
        "Relógio de parede",
        "parede",
        "35",
        _m("35", "Redondo 35", 350, 45, 350, elevacao=1700),
    ),
    _enfeite(
        "prato_parede",
        "Pratos de parede",
        "parede",
        "trio",
        _m("trio", "Trio de pratos", 720, 35, 230, elevacao=1500),
    ),
    _enfeite(
        "prateleira_parede",
        "Prateleira de parede",
        "parede",
        "80",
        _m("80", "80 × 20", 800, 200, 35, elevacao=1400),
        _m("120", "120 × 25", 1200, 250, 35, elevacao=1400),
    ),
    ItemCatalogo(
        tipo="sob_medida",
        nome="Móvel sob medida",
        categoria=Categoria.SOB_MEDIDA,
        simbolo=Simbolo.GENERICO,
        lados_uso=("frente",),
        modelos=(_m("padrao", "Caixa (80 × 50 × 80)", 800, 500, 800),),
        modelo_padrao="padrao",
    ),
)
"""O último, ``sob_medida``, é o móvel criado do zero: nome e medidas livres; dá para
montar por dentro (``construcao``) como planejado."""

CATALOGO: dict[str, ItemCatalogo] = {i.tipo: i for i in _ITENS}


def item_do_tipo(tipo: str) -> ItemCatalogo | None:
    return CATALOGO.get(tipo)


def lados_de_uso(tipo: str) -> tuple[Lado, ...]:
    """Lados de uso do tipo; fora do catálogo, só a frente."""
    item = CATALOGO.get(tipo)
    return item.lados_uso if item else ("frente",)


def _medida(valor: int, origem: str, obs: str) -> dict[str, Any]:
    return {"valor": valor, "origem": origem, "obs": obs}


def novo_movel(
    tipo: str,
    id_: str,
    centro: tuple[int, int],
    modelo: str | None = None,
    rotacao: int = 0,
    nome: str | None = None,
    medidas: dict[str, int] | None = None,
    origem_medidas: str = "estimada",
) -> dict[str, Any]:
    """Móvel pronto para ``comodos/<comodo>.json`` a partir do catálogo.

    As medidas vêm do modelo do catálogo como ``estimada``; as passadas em
    ``medidas`` (largura, profundidade, altura, elevacao, largura_porta)
    substituem as do modelo com ``origem_medidas``.

    Levanta ``KeyError`` se o tipo ou o modelo não existirem no catálogo.
    """
    item = CATALOGO.get(tipo)
    if item is None:
        raise KeyError(f"tipo '{tipo}' não está no catálogo ({', '.join(sorted(CATALOGO))})")
    mod = item.modelo(modelo)
    if mod is None:
        ids = ", ".join(m.id for m in item.modelos)
        raise KeyError(f"modelo '{modelo}' não existe para '{tipo}' ({ids})")
    medidas = medidas or {}
    desconhecidas = set(medidas) - {
        "largura",
        "profundidade",
        "altura",
        "elevacao",
        "largura_porta",
    }
    if desconhecidas:
        raise KeyError(f"medida(s) desconhecida(s): {', '.join(sorted(desconhecidas))}")
    origem_cat = f"estimada: padrão do catálogo ({item.nome.lower()} {mod.nome})"

    def med(campo: str, padrao: int | None) -> dict[str, Any] | None:
        if campo in medidas:
            return _medida(medidas[campo], origem_medidas, "informada ao adicionar o móvel")
        return None if padrao is None else _medida(padrao, "estimada", origem_cat)

    movel: dict[str, Any] = {
        "id": id_,
        "tipo": tipo,
        "modelo": mod.id,
        "nome": nome or item.nome,
        "centro": list(centro),
        "rotacao": rotacao,
        "largura": med("largura", mod.largura),
        "profundidade": med("profundidade", mod.profundidade),
        "altura": med("altura", mod.altura),
    }
    from interiores_core import sala_planejada  # evita ciclo

    opcionais = {
        "elevacao": med("elevacao", mod.elevacao),
        "portas": mod.portas,
        "largura_porta": med("largura_porta", mod.largura_porta),
        "polegadas": mod.polegadas,
        "forma": mod.forma,
    }
    movel.update({k: v for k, v in opcionais.items() if v is not None})
    if item.simbolo is Simbolo.BANCADA:  # já vem montada (tampo, pernas, módulos do modelo)
        from interiores_core import bancada  # evita ciclo
        from interiores_core.modelo import Movel

        movel["bancada"] = bancada.bancada_sugerida(Movel.model_validate(movel))
    if (tipo, mod.id) in sala_planejada.PLANEJADOS_PRONTOS:  # já vem montado por dentro
        from interiores_core import planejado
        from interiores_core.modelo import Movel

        if tipo == "aparador":
            movel["pes"] = "metalico"
        movel["construcao"] = planejado.construcao_sugerida(Movel.model_validate(movel))
    return movel


def exportar() -> dict[str, Any]:
    """Catálogo em formato JSON (para o frontend)."""
    from interiores_core.acabamentos import ACABAMENTOS, PES, PUXADORES  # evita ciclo

    return {
        "versao": 1,
        "itens": [i.model_dump(mode="json") for i in _ITENS],
        "acabamentos": {k: a.nome for k, a in ACABAMENTOS.items()},
        "puxadores": dict(PUXADORES),
        "pes": dict(PES),
    }
