"""Modelo do projeto: Projeto → Imóvel → Pavimento → (paredes, aberturas, estrutura,
instalações, cômodos).

Coordenadas são globais por pavimento, em mm inteiros, com o eixo y para cima
(origem num canto de referência do croqui). Cômodos não têm origem própria.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from interiores_core.medidas import LIMITE_MM, Medida

SCHEMA_VERSION = 1
EXTERNO = "externo"
"""Valor de lado de parede / destino de porta que não é um cômodo modelado."""

Id = Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9_-]*$", max_length=64)]
_Coordenada = Annotated[StrictInt, Field(ge=-LIMITE_MM, le=LIMITE_MM)]
Ponto = tuple[_Coordenada, _Coordenada]


class _Modelo(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---------------------------------------------------------------- paredes


class Parede(_Modelo):
    """Parede como entidade própria, compartilhada entre cômodos.

    ``lado_a`` é o cômodo à **esquerda** de quem anda de ``inicio`` para ``fim``;
    ``lado_b``, o da direita. Use ``"externo"`` quando não houver cômodo modelado.
    """

    id: Id
    inicio: Ponto
    fim: Ponto
    espessura: Medida
    lado_a: str
    lado_b: str
    altura: Medida | None = Field(None, description="Se omitida, vale o pé-direito.")


# ---------------------------------------------------------------- aberturas


class _AberturaBase(_Modelo):
    id: Id
    parede: str
    distancia_inicio: Medida = Field(description="Do início da parede até o vão.")
    largura: Medida
    altura: Medida
    guarnicao: Medida | None = Field(
        None, description="Largura da guarnição (moldura em volta do vão, nas duas faces)."
    )


class Porta(_AberturaBase):
    """Porta: liga dois cômodos e tem sentido de abertura."""

    tipo: Literal["porta"]
    de: str
    para: str
    folha: Literal["giro", "correr", "correr_central", "camarao", "embutida", "pivotante"] = "giro"
    """``correr_central``: duas folhas de correr que se encontram no meio do vão e abrem uma
    para cada lado (cada uma corre metade da largura por cima da parede). ``camarao``: duas
    folhas que dobram para um lado (varre metade da largura).
    ``embutida``: de correr para dentro da parede (``dobradica`` diz para que lado; a parede
    precisa de uma largura livre ao lado do vão). ``pivotante``: gira num eixo a ``pivo`` do
    lado da dobradiça e varre os dois lados da parede."""
    abre_para: str | None = Field(
        None,
        description=(
            "Cômodo (de/para) para onde a folha gira (na pivotante, o lado maior). "
            "Obrigatório se giro, camarão ou pivotante."
        ),
    )
    dobradica: Literal["inicio", "fim"] | None = Field(
        None,
        description=(
            "Lado do vão com a dobradiça (ou o pivô), no sentido da parede; na embutida, o "
            "lado para onde a folha corre."
        ),
    )
    pivo: Medida | None = Field(
        None,
        description="Pivotante: do lado da dobradiça até o eixo; sem valor = 150 mm.",
    )
    estilo: Literal["lisa", "almofadada", "vidro", "veneziana", "temperado"] | None = Field(
        None,
        description="Acabamento da folha (só visual): ``vidro`` é a folha com visor; "
        "``temperado``, a folha toda de vidro. Sem valor = lisa.",
    )
    modelo: str | None = Field(
        None, description="Modelo do catálogo de portas de onde vieram as medidas."
    )


class Janela(_AberturaBase):
    """Janela com peitoril (altura do piso até o vão)."""

    tipo: Literal["janela"]
    peitoril: Medida
    abertura: Literal["correr", "basculante", "maxim_ar", "abrir", "fixa"] | None = Field(
        None, description="Como a janela abre; sem valor = de correr."
    )
    folhas: int | None = Field(
        None, ge=1, le=6, description="Número de folhas (correr/abrir); sem valor = 2."
    )
    veneziana: bool = Field(
        False, description="Com folhas de veneziana por fora (de correr ou de abrir)."
    )
    modelo: str | None = Field(
        None, description="Modelo do catálogo de janelas de onde vieram as medidas."
    )


Abertura = Annotated[Porta | Janela, Field(discriminator="tipo")]


# ---------------------------------------------------------------- estrutura


class Pilar(_Modelo):
    id: Id
    tipo: Literal["pilar"]
    centro: Ponto
    largura: Medida = Field(description="Dimensão em x.")
    profundidade: Medida = Field(description="Dimensão em y.")


class Viga(_Modelo):
    id: Id
    tipo: Literal["viga"]
    inicio: Ponto
    fim: Ponto
    largura: Medida
    altura: Medida = Field(description="Quanto a viga desce abaixo da laje.")


Contorno = Annotated[
    list[Ponto], Field(min_length=3, description="Polígono em mm (sem repetir o 1º ponto).")
]


class Laje(_Modelo):
    """Laje de cobertura do pavimento: o teto dele e o piso do andar de cima.

    Fica em cima das paredes (do pé-direito para cima). Sem ``contorno``, cobre o pavimento
    inteiro por fora das paredes. ``furos``: vãos na laje (escada, shaft, claraboia).
    """

    id: Id
    tipo: Literal["laje"]
    espessura: Medida
    sistema: Literal["macica", "pre_moldada"] = Field(
        "pre_moldada",
        description="``macica`` (concreto moldado no local) ou ``pre_moldada`` (vigotas e "
        "lajotas/EPS).",
    )
    contorno: Contorno | None = Field(
        None, description="Sem contorno: o pavimento inteiro, por fora das paredes."
    )
    furos: list[Contorno] = Field(default_factory=list)


class Escada(_Modelo):
    """Escada de alvenaria do pavimento para o de cima.

    ``inicio`` é o meio da borda do 1º degrau (onde se começa a subir) e ``direcao`` o
    sentido da subida em graus (0 = +x, 90 = +y). No caracol/leque, ``inicio`` é o centro e
    ``direcao`` o ângulo do 1º degrau. Degraus, espelho e piso saem da conta
    (:mod:`interiores_core.escadas`); a laje do pavimento ganha o furo sozinha.
    """

    id: Id
    tipo: Literal["escada"]
    forma: Literal["reta", "L", "U", "caracol"] = "reta"
    inicio: Ponto
    direcao: int = Field(0, ge=0, lt=360, description="Sentido da subida (graus).")
    largura: Medida = Field(description="Largura do lance (no caracol, do degrau).")
    gira: Literal["esquerda", "direita"] = Field(
        "esquerda", description="L, U e caracol: para que lado a escada vira subindo."
    )
    degraus_primeiro_lance: int | None = Field(
        None, ge=1, description="L e U: pisos antes do patamar (sem valor: metade)."
    )
    desnivel: Medida | None = Field(
        None, description="Altura a vencer; sem valor: pé-direito + espessura da laje."
    )
    piso: Medida | None = Field(
        None, description="Profundidade do degrau; sem valor: pela fórmula de Blondel."
    )
    guarda_corpo: bool = Field(
        True,
        description="Guarda-corpo nos lados da escada sem parede e em volta do vão no andar "
        "de cima (menos onde se chega).",
    )


ALTURA_GUARDA_CORPO_PADRAO = 1100
"""mm: guarda-corpo de varanda/sacada (NBR 14718: no mínimo 1,10 m)."""
LARGURA_PAINEL_GUARDA_CORPO = 1200
"""mm: painel do guarda-corpo de vidro entre dois montantes."""
LARGURA_FOLHA_ENVIDRACAMENTO = 700
"""mm: largura de folha que o envidraçamento procura quando o número de folhas é automático."""


class Envidracamento(_Modelo):
    """Varanda/sacada de vidro num trecho de parede.

    Do trecho some a parede: embaixo fica o guarda-corpo (de vidro, com montantes e corrimão
    de alumínio, de alvenaria — a mureta — ou nenhum) e, em cima, ou folhas de vidro
    retráteis até o alto da parede, que correm num trilho e recolhem num canto
    (``em_cima="retratil"``), ou nada: a sacada aberta, só com o guarda-corpo
    (``em_cima="aberto"``). Para os desenhos, as checagens e a tinta, o trecho conta como um
    vão (ver :meth:`Pavimento.vaos`).
    """

    id: Id
    tipo: Literal["envidracamento"]
    parede: str
    distancia_inicio: Medida = Field(description="Do início da parede até o envidraçamento.")
    largura: Medida = Field(description="Comprimento do envidraçamento ao longo da parede.")
    guarda_corpo: Literal["vidro", "alvenaria", "nenhum"] = Field(
        "vidro",
        description="``vidro`` (vidro fixo com corrimão/trilho em cima), ``alvenaria`` (mureta) "
        "ou ``nenhum`` (folhas desde o piso).",
    )
    altura_guarda_corpo: Medida | None = Field(
        None, description="Altura do guarda-corpo (vidro ou mureta); sem valor = 1,10 m."
    )
    folhas: int | None = Field(
        None, ge=1, le=40, description="Número de folhas de vidro; sem valor = ~70 cm cada."
    )
    recolhe: Literal["inicio", "fim", "ambos"] = Field(
        "inicio",
        description="Para que canto as folhas correm e se empilham (no sentido da parede).",
    )
    em_cima: Literal["retratil", "aberto"] = Field(
        "retratil",
        description="Acima do guarda-corpo: ``retratil`` (folhas de vidro até o alto da "
        "parede) ou ``aberto`` (sacada aberta, só o guarda-corpo).",
    )

    @property
    def altura_base(self) -> int:
        """Altura do piso até onde começam as folhas (topo do guarda-corpo; 0 sem ele)."""
        if self.guarda_corpo == "nenhum":
            return 0
        return (
            self.altura_guarda_corpo.valor
            if self.altura_guarda_corpo
            else ALTURA_GUARDA_CORPO_PADRAO
        )

    @property
    def n_folhas(self) -> int:
        """Folhas retráteis (0 na sacada aberta)."""
        if self.em_cima == "aberto":
            return 0
        return self.folhas or max(1, round(self.largura.valor / LARGURA_FOLHA_ENVIDRACAMENTO))

    @property
    def n_paineis_guarda_corpo(self) -> int:
        """Painéis do guarda-corpo de vidro, entre montantes (~1,20 m cada)."""
        return max(1, round(self.largura.valor / LARGURA_PAINEL_GUARDA_CORPO))


ElementoEstrutural = Annotated[
    Pilar | Viga | Laje | Escada | Envidracamento, Field(discriminator="tipo")
]


# ---------------------------------------------------------------- instalações


class TipoInstalacao(StrEnum):
    TOMADA = "tomada"
    INTERRUPTOR = "interruptor"
    PONTO_LUZ = "ponto_luz"
    AGUA_FRIA = "agua_fria"
    AGUA_QUENTE = "agua_quente"
    ESGOTO = "esgoto"
    RALO = "ralo"
    GAS = "gas"


class PontoInstalacao(_Modelo):
    """Ponto (tomada, interruptor, saída de água...) com altura do piso."""

    id: Id
    forma: Literal["ponto"]
    tipo: TipoInstalacao
    posicao: Ponto
    altura: Medida
    parede: str | None = None
    comodo: str | None = Field(
        None,
        description=(
            "Cômodo atendido pelo ponto. Obrigatório em parede entre dois cômodos: "
            "diz de que lado da parede ele fica."
        ),
    )
    obs: str | None = None


class TrechoInstalacao(_Modelo):
    """Trecho de tubulação/eletroduto. Se embutido, gera faixa de "não furar"."""

    id: Id
    forma: Literal["trecho"]
    tipo: TipoInstalacao
    caminho: list[Ponto] = Field(min_length=2)
    altura: Medida
    embutido: bool = True
    obs: str | None = None


Instalacao = Annotated[PontoInstalacao | TrechoInstalacao, Field(discriminator="forma")]


# ---------------------------------------------------------------- cômodos


class TipoComodo(StrEnum):
    QUARTO = "quarto"
    SALA = "sala"
    COZINHA = "cozinha"
    BANHEIRO = "banheiro"
    LAVABO = "lavabo"
    AREA_SERVICO = "area_servico"
    ESCRITORIO = "escritorio"
    CORREDOR = "corredor"
    VARANDA = "varanda"
    GARAGEM = "garagem"
    OUTRO = "outro"


Cor = Annotated[
    str, Field(pattern=r"^#[0-9a-fA-F]{6}$", description="Cor em hexadecimal: #RRGGBB.")
]


# ---------------------------------------------------------------- acabamentos


TipoRevestimento = Literal[
    "porcelanato", "ceramica", "pastilha", "pedra", "tijolinho", "cimento",
    "madeira", "laminado", "vinilico",
]  # fmt: skip
TipoForro = Literal["gesso", "madeira", "ripado", "pvc"]


class Revestimento(_Modelo):
    """O que cobre o piso (ou a parede): material, tamanho da peça e como é assentado.

    Nomes, tamanhos de loja e padrões de cada tipo: ``interiores_core.revestimentos``."""

    tipo: TipoRevestimento
    cor: Cor | None = Field(None, description="Cor da peça; sem ela, a padrão do tipo.")
    comprimento: Medida | None = Field(
        None, description="Lado comprido da peça. Cimento não tem peça (sem medidas)."
    )
    largura: Medida | None = Field(None, description="Lado curto da peça (ou da tábua).")
    acabamento: Literal["polido", "acetinado", "fosco"] | None = None
    rejunte: Cor | None = Field(None, description="Sem ela, um tom mais escuro que a peça.")
    assentamento: Literal["reto", "amarrado", "diagonal"] | None = Field(
        None, description="Sem ele: tábua e tijolinho amarrados, o resto reto."
    )
    girar: bool = Field(
        False, description="Peças viradas 90° (tábuas no outro sentido, placa em pé)."
    )
    caixa_m2: float | None = Field(
        None, gt=0, le=20, description="m² por caixa, do rótulo; sem ele, uma estimativa."
    )

    @model_validator(mode="after")
    def _peca(self) -> Self:
        if self.tipo != "cimento":
            if self.comprimento is None or self.largura is None:
                raise ValueError("revestimento em peças precisa de comprimento e largura")
            if min(self.comprimento.valor, self.largura.valor) < 10:
                raise ValueError("peça pequena demais (mínimo 10 mm)")
        return self


class RevestimentoParede(Revestimento):
    """Revestimento na face da parede voltada para o cômodo, inteira ou numa faixa."""

    parede: str | None = Field(
        None, description="Sem ela, vale para as paredes do cômodo que não têm um próprio."
    )
    de: Medida | None = Field(None, description="Onde começa (do piso); sem ela, no piso.")
    ate: Medida | None = Field(None, description="Onde termina (do piso); sem ela, no teto.")

    @model_validator(mode="after")
    def _faixa(self) -> Self:
        if self.ate is not None and self.ate.valor <= (self.de.valor if self.de else 0):
            raise ValueError("o revestimento termina abaixo de onde começa")
        return self


class Forro(_Modelo):
    """Forro abaixo da laje. Cômodo sem forro tem a laje pintada."""

    tipo: TipoForro
    rebaixo: Medida = Field(description="Do pé-direito até a face de baixo do forro.")
    borda: Literal["simples", "tabica", "sanca"] = Field(
        "simples",
        description="Só no gesso. Tabica: vão de sombra junto da parede. Sanca: moldura em "
        "volta com luz embutida e o meio na altura da laje.",
    )
    cor: Cor | None = None
    regua: Medida | None = Field(None, description="Largura da régua ou da ripa.")
    girar: bool = Field(False, description="Réguas no outro sentido.")

    @model_validator(mode="after")
    def _so_gesso(self) -> Self:
        if self.tipo != "gesso" and self.borda != "simples":
            raise ValueError("tabica e sanca são do forro de gesso")
        if self.regua is not None and self.regua.valor < 10:
            raise ValueError("régua estreita demais (mínimo 10 mm)")
        return self


class Comodo(_Modelo):
    """Cômodo: polígono derivado das paredes que o delimitam (não digitado à parte)."""

    id: Id
    nome: str
    tipo: TipoComodo
    paredes: list[str] = Field(min_length=3)
    piso: str | None = Field(None, description="Acabamento do piso.")
    teto: str | None = Field(None, description="Acabamento do teto.")
    pe_direito: Medida | None = Field(None, description="Se omitido, vale o do pavimento.")
    revestimento_piso: Revestimento | None = Field(
        None, description="Piso escolhido peça a peça; vale mais que o texto de ``piso``."
    )
    revestimentos: list[RevestimentoParede] | None = Field(
        None, description="Paredes com cerâmica, pedra, madeira... (uma entrada por parede)."
    )
    forro: Forro | None = Field(None, description="Sem ele, laje pintada.")

    @model_validator(mode="after")
    def _um_por_parede(self) -> Self:
        paredes = [r.parede for r in self.revestimentos or []]
        if len(paredes) != len(set(paredes)):
            raise ValueError("cada parede tem um revestimento só")
        return self


# ---------------------------------------------------------------- pavimento / imóvel


class Pavimento(_Modelo):
    id: Id
    nome: str | None = None
    cota_piso: Medida
    pe_direito: Medida
    rodape: Medida | None = Field(None, description="Altura do rodapé.")
    paredes: list[Parede] = Field(default_factory=list)
    aberturas: list[Abertura] = Field(default_factory=list)
    estrutura: list[ElementoEstrutural] = Field(default_factory=list)
    instalacoes: list[Instalacao] = Field(default_factory=list)
    comodos: list[Comodo] = Field(default_factory=list)

    def parede(self, id_: str) -> Parede | None:
        return next((p for p in self.paredes if p.id == id_), None)

    def envidracamento(self, id_: str) -> Envidracamento | None:
        return next(
            (e for e in self.estrutura if isinstance(e, Envidracamento) and e.id == id_), None
        )

    def vaos(self) -> list[Porta | Janela]:
        """As aberturas e, no fim, os envidraçamentos como janelas do mesmo trecho: o vão vai
        do topo da mureta (de alvenaria) ou do piso até o alto da parede. É o que desenhos,
        tinta e checagens recortam da parede; :meth:`envidracamento` diz se um vão é um deles.
        """
        vaos: list[Porta | Janela] = list(self.aberturas)
        for e in self.estrutura:
            if not isinstance(e, Envidracamento):
                continue
            parede = self.parede(e.parede)
            topo = parede.altura if parede and parede.altura else self.pe_direito
            mureta = e.guarda_corpo == "alvenaria"
            peitoril = e.altura_base if mureta else 0
            obs = f"envidraçamento '{e.id}'"
            vaos.append(
                Janela(
                    id=e.id,
                    tipo="janela",
                    parede=e.parede,
                    distancia_inicio=e.distancia_inicio,
                    largura=e.largura,
                    peitoril=(
                        e.altura_guarda_corpo
                        if mureta and e.altura_guarda_corpo
                        else Medida(valor=peitoril, origem="projeto", obs=obs)
                    ),
                    altura=Medida(valor=max(topo.valor - peitoril, 1), origem=topo.origem, obs=obs),
                    # as folhas (pode ter mais de 6) vêm do envidraçamento, não daqui
                    abertura="fixa",
                )
            )
        return vaos

    def comodo(self, id_: str) -> Comodo | None:
        return next((c for c in self.comodos if c.id == id_), None)


class Imovel(_Modelo):
    tipo: Literal["casa", "apartamento"]
    endereco_apelido: str | None = None


class Projeto(_Modelo):
    """Raiz do ``projeto.json``."""

    schema_version: Literal[1]
    projeto: Id
    imovel: Imovel
    pavimentos: list[Pavimento] = Field(min_length=1)

    def pavimento_do_comodo(self, comodo_id: str) -> Pavimento | None:
        return next((p for p in self.pavimentos if p.comodo(comodo_id)), None)


# ---------------------------------------------------------------- comodos/<id>.json


class Chapa(_Modelo):
    """Material de chapa (MDF, MDP, HDF...) e sua espessura."""

    material: str = Field(description='Ex.: "MDF branco", "MDP carvalho", "HDF branco".')
    espessura: Medida


class Espaco(_Modelo):
    """Espaço dentro de um vão, de baixo para cima.

    Entre dois espaços seguidos entra uma prateleira, exceto entre duas gavetas
    (que ficam empilhadas). ``altura`` é a altura livre do espaço (na gaveta, a
    altura da frente); se faltar, divide igualmente o que sobra no vão.
    """

    tipo: Literal["gaveta", "nicho", "cabideiro"]
    altura: Medida | None = None


class Vao(_Modelo):
    """Coluna do móvel entre duas divisórias (ou entre a lateral e uma divisória)."""

    largura: Medida | None = Field(
        None, description="Largura livre; se faltar, divide igualmente o que sobra."
    )
    espacos: list[Espaco] = Field(min_length=1, description="De baixo para cima.")
    porta: bool = Field(
        True, description="Com portas de abrir: se este vão tem porta (False = nicho aberto)."
    )


class Construcao(_Modelo):
    """Como o móvel planejado é construído por dentro (marcenaria em chapa).

    Caixa com laterais inteiras, base e tampo entre as laterais, divisórias entre a
    base e o tampo, fundo sobreposto, portas sobrepostas (de abrir, por vão) ou de
    correr (no móvel todo, conforme ``Movel.portas``) e gavetas com corrediça
    telescópica.
    """

    chapa: Chapa
    fundo: Chapa
    rodape: Medida | None = Field(None, description="Altura do rodapé (base recuada).")
    vaos: list[Vao] = Field(min_length=1, description="Da esquerda para a direita (de frente).")


class ModuloBancada(_Modelo):
    """Módulo planejado embaixo do tampo da bancada (gaveteiro, nicho, armário).

    Fica no piso, encostado no fundo do trecho, com a altura livre sob o tampo; por
    dentro é montado como qualquer planejado (``construcao``).
    """

    id: Id
    trecho: Literal["costas", "braco"] = Field(
        "costas",
        description=(
            "Trecho do tampo: ``costas`` (o comprido, encostado na parede) ou ``braco`` (o "
            "braço do L, que vem para a frente)."
        ),
    )
    distancia: Medida = Field(
        description=(
            "Da ponta do trecho até a lateral do módulo: nas costas, da ponta esquerda de "
            "quem olha de frente; no braço do L, da ponta do braço."
        )
    )
    largura: Medida
    profundidade: Medida | None = Field(
        None, description="Sem valor: a do trecho menos 20 mm de beiral do tampo."
    )
    portas: Literal["abrir"] | None = Field(None, description="Portas de abrir por vão.")
    construcao: Construcao


class Bancada(_Modelo):
    """Bancada ou mesa planejada: tampo reto ou em L (``Movel.forma``), pernas onde o
    tampo não tem apoio (pontas livres, canto do L, vãos longos) e módulos embaixo."""

    tampo: Chapa
    pernas: Literal["metal", "madeira", "painel"] = Field(
        "metal",
        description=(
            "``metal``: tubo 50 × 50 com sapata; ``madeira``: pé pronto; ``painel``: as "
            "pontas livres viram painel de chapa (o canto continua com perna de metal)."
        ),
    )
    modulos: list[ModuloBancada] = Field(default_factory=list)


AcabamentoMovel = Literal[
    "madeira_clara",
    "madeira_escura",
    "amadeirado",
    "branco_fosco",
    "laca_brilho",
    "preto_fosco",
    "nogueira",
    "fendi_brilho",
    "inox",
    "reflecta",
]


class Movel(_Modelo):
    """Móvel posicionado pelo centro, com rotação em graus (sentido anti-horário).

    Convenção de orientação: com ``rotacao: 0`` o móvel tem as **costas para -y**
    (para baixo na planta) e a **frente para +y**. A largura corre em x e a
    profundidade em y. A rotação gira o móvel em torno do centro, então a frente
    aponta para: 0 → +y, 90 → -x, 180 → -y, 270 → +x.

    "Costas" é o lado que encosta na parede: cabeceira da cama, fundo do
    guarda-roupa. "Frente" é o lado de uso: pés da cama, portas do guarda-roupa.
    """

    id: Id
    tipo: str = Field(
        description="Tipo do catálogo (cama, guarda_roupa, sofa, tv...); fora dele vira caixa."
    )
    modelo: str | None = Field(None, description="Modelo do catálogo de onde vieram as medidas.")
    nome: str | None = None
    centro: Ponto
    rotacao: Literal[0, 90, 180, 270] = Field(
        0,
        description=(
            "Graus, anti-horário. Em 0 as costas ficam para -y e a frente para +y; "
            "a frente aponta para 0: +y, 90: -x, 180: -y, 270: +x."
        ),
    )
    largura: Medida = Field(description="Dimensão ao longo do eixo x antes da rotação.")
    profundidade: Medida = Field(
        description="Dimensão de costas a frente (eixo y antes da rotação)."
    )
    altura: Medida
    portas: Literal["abrir", "correr"] | None = Field(
        None,
        description=(
            "Portas na frente do móvel (guarda-roupa, armário). Define o espaço livre "
            "exigido à frente: de abrir precisa de mais."
        ),
    )
    largura_porta: Medida | None = Field(
        None, description="Largura de cada folha de porta de abrir (para o espaço de giro)."
    )
    acabamento: AcabamentoMovel | None = Field(
        None, description="Material da caixa (só visual); sem valor = o padrão do tipo."
    )
    puxador: Literal["barra", "botao", "perfil", "cava"] | None = Field(
        None, description="Tipo de puxador das portas e gavetas (só visual); sem valor = barra."
    )
    pes: Literal["quadrado", "palito", "metalico", "rodape"] | None = Field(
        None, description="Tipo de pé (só visual); sem valor = o padrão do tipo."
    )
    elevacao: Medida | None = Field(
        None,
        description=(
            "Do piso até a base do móvel (TV na parede, armário aéreo). Móvel elevado "
            "não ocupa o piso: não conta para passagem nem para o giro de portas."
        ),
    )
    polegadas: int | None = Field(None, ge=10, le=150, description="Diagonal da tela (TV).")
    construcao: Construcao | None = Field(
        None, description="Móvel planejado: estrutura interna para desenho e lista de corte."
    )
    bancada: Bancada | None = Field(
        None,
        description="Bancada/mesa planejada: tampo, pernas e módulos (desenho e lista de corte).",
    )
    forma: Literal["arredondado", "redondo", "L"] | None = Field(
        None,
        description=(
            "Forma vista de cima (vazio = retangular): cantos arredondados (``raio``), redondo "
            "ou oval (círculo se largura = profundidade) ou em L (``braco``, ``lado_l``). "
            "Largura e profundidade continuam sendo a caixa em volta."
        ),
    )
    raio: Medida | None = Field(None, description="Raio dos cantos (forma arredondado).")
    braco: Medida | None = Field(
        None, description="Largura dos braços do L (forma L): a faixa das costas e a do lado."
    )
    lado_l: Literal["esquerda", "direita"] | None = Field(
        None,
        description="Lado do braço que vem para a frente, olhando de frente (padrão: esquerda).",
    )

    @model_validator(mode="after")
    def _forma_cabe(self) -> Movel:
        menor = min(self.largura.valor, self.profundidade.valor)
        if self.forma is not None and self.construcao is not None:
            raise ValueError("móvel planejado (com construção) só pode ser retangular")
        if self.bancada is not None and self.construcao is not None:
            raise ValueError("bancada não tem construção própria: use os módulos dela")
        if self.bancada is not None and self.forma not in (None, "L"):
            raise ValueError("bancada planejada é reta ou em L")
        if self.forma == "arredondado" and self.raio and self.raio.valor * 2 > menor:
            raise ValueError(f"raio de {self.raio.valor} mm não cabe: no máximo {menor // 2} mm")
        if self.forma == "L" and self.braco and not 0 < self.braco.valor < menor:
            raise ValueError(
                f"braço do L de {self.braco.valor} mm: precisa ser menor que {menor} mm"
            )
        return self

    @property
    def ocupa_piso(self) -> bool:
        return self.elevacao is None or self.elevacao.valor == 0


class DadosComodo(_Modelo):
    """Raiz de ``comodos/<comodo>.json``: mobiliário e dados específicos."""

    schema_version: Literal[1]
    comodo: Id
    moveis: list[Movel] = Field(default_factory=list)


# ---------------------------------------------------------------- variacoes/<comodo>/*.json


class CoresVariacao(_Modelo):
    """Paleta de uma variação. Tudo opcional: o que faltar usa a cor padrão."""

    parede: Cor | None = None
    """Cor geral das paredes do cômodo."""
    paredes: dict[str, Cor] = Field(
        default_factory=dict,
        description=(
            "Cor por parede (id), que substitui a geral: parede de destaque. Vale para a "
            "face voltada para este cômodo (a outra face é de outro cômodo)."
        ),
    )
    piso: Cor | None = None
    teto: Cor | None = None
    rodape: Cor | None = None
    moveis: dict[str, Cor] = Field(
        default_factory=dict,
        description="Cor por id de móvel ou por tipo (o id tem prioridade).",
    )
    pecas: dict[str, dict[str, Cor]] = Field(
        default_factory=dict,
        description=(
            'Cor por parte do móvel, por id ou tipo: {"guarda-roupa": {"portas": '
            '"#ffffff", "puxadores": "#222222"}} (o id tem prioridade). Partes: '
            "ver ``interiores_core.partes``; o que não tiver cor usa a do móvel."
        ),
    )


class Variacao(_Modelo):
    """Raiz de ``variacoes/<comodo>/<nome>.json``: uma alternativa de acabamento.

    Variações nunca alteram o ``projeto.json`` base (CLAUDE.md §7).
    """

    schema_version: Literal[1]
    comodo: Id
    nome: str | None = Field(None, description="Nome para exibir; o id é o nome do arquivo.")
    descricao: str | None = None
    cores: CoresVariacao = Field(default_factory=CoresVariacao)
