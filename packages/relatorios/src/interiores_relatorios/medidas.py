"""Planilha com todas as medidas do projeto (.xlsx): uma aba por cômodo.

- **Resumo**: cômodos, áreas, pé-direito e de onde vieram as medidas;
- **uma aba por cômodo**: paredes, portas e janelas, pontos, estrutura e móveis;
- **Todas as medidas**: a lista completa (até o interior dos planejados), para filtrar;
- **Falta medir**: só os chutes, com uma coluna em branco para levar com a trena.

A cor da célula diz a origem: verde = medido, azul = decidido, amarelo = chute.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal

from openpyxl import Workbook
from openpyxl.cell import Cell
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from interiores_core import catalogo, geometria, revestimentos
from interiores_core.carregar import ProjetoCarregado
from interiores_core.medidas import Medida, Origem, medidas_em
from interiores_core.modelo import (
    Comodo,
    Movel,
    Parede,
    Pavimento,
    PontoInstalacao,
    Porta,
)

Unidade = Literal["mm", "cm", "m"]

AVISO_OBRA = "PRELIMINAR — NÃO USAR PARA OBRA"
NEGRITO = Font(bold=True)
TITULO = Font(bold=True, size=14)
SECAO = Font(bold=True, size=12)
VERMELHO = Font(bold=True, color="C00000", size=12)
CABECALHO = PatternFill("solid", fgColor="DDDDDD")
CORES = {
    Origem.TRENA: PatternFill("solid", fgColor="D5EBD3"),
    Origem.PROJETO: PatternFill("solid", fgColor="D3E3F3"),
    Origem.ESTIMADA: PatternFill("solid", fgColor="FFEFB8"),
}
NOME_ORIGEM = {
    Origem.TRENA: "Medi",
    Origem.PROJETO: "Quero assim",
    Origem.ESTIMADA: "Chute",
}
_DIVISOR: dict[Unidade, int] = {"mm": 1, "cm": 10, "m": 1000}
_FORMATO: dict[Unidade, str] = {"mm": "0", "cm": "0.0", "m": "0.000"}

_CAMPOS = {
    "altura_guarda_corpo": "altura do guarda-corpo",
    "bancada": "bancada",
    "braco": "largura do braço do L",
    "chapa": "chapa",
    "construcao": "por dentro",
    "cota_piso": "altura do piso do andar",
    "desnivel": "desnível",
    "diametro": "diâmetro",
    "distancia": "distância da ponta",
    "distancia_inicio": "distância do início da parede",
    "elevacao": "altura do piso até a base",
    "espacos": "espaço",
    "guarnicao": "guarnição",
    "largura_porta": "largura da folha da porta",
    "modulos": "módulo",
    "pe_direito": "pé-direito",
    "revestimento_piso": "piso",
    "revestimentos": "parede revestida",
    "rebaixo": "desce do teto",
    "regua": "largura da régua",
    "de": "começa a (do piso)",
    "ate": "termina a (do piso)",
    "peitoril": "peitoril",
    "pivo": "distância até o eixo",
    "raio": "raio dos cantos",
    "rodape": "rodapé",
    "vaos": "vão",
}
_TIPOS = {
    "agua_fria": "Água fria",
    "agua_quente": "Água quente",
    "envidracamento": "Vidro da varanda",
    "gas": "Gás",
    "ponto_luz": "Luz",
}

Valor = Medida | str | int | float | None


def _campo(caminho: str) -> str:
    """``construcao.vaos[0].largura`` → ``por dentro · vão 1 · largura``."""
    partes = []
    for nome, indice in re.findall(r"([^.\[\]]+)(?:\[([^\]]*)\])?", caminho):
        texto = _CAMPOS.get(nome, nome.replace("_", " "))
        if indice:
            texto += f" {int(indice) + 1}" if indice.isdigit() else f" {indice}"
        partes.append(texto)
    return " · ".join(partes)


def _tipo_movel(m: Movel) -> str:
    item = catalogo.item_do_tipo(m.tipo)
    return item.nome if item else _tipo(m.tipo)


def _tipo(tipo: str) -> str:
    return _TIPOS.get(tipo, tipo.replace("_", " ").capitalize())


@dataclass(frozen=True)
class Linha:
    """Uma medida da lista completa."""

    pavimento: str
    comodo: str
    grupo: str
    item: str
    campo: str
    medida: Medida


def _nomes(pav: Pavimento) -> dict[str, str]:
    return {c.id: c.nome for c in pav.comodos}


def _lados(nomes: dict[str, str], p: Parede) -> str:
    return " | ".join(nomes.get(x, "fora" if x == "externo" else x) for x in (p.lado_a, p.lado_b))


def linhas(carregado: ProjetoCarregado, comodo: str | None = None) -> Iterator[Linha]:
    """Toda medida do escopo, uma vez só (a parede entre dois cômodos não se repete)."""
    for pav, ids in _escopo(carregado, comodo):
        andar = pav.nome or pav.id
        inteiro = next(p for p in carregado.projeto.pavimentos if p.id == pav.id)
        nomes = _nomes(inteiro)  # o recorte do cômodo não tem os vizinhos
        for campo in ("cota_piso", "pe_direito", "rodape"):
            valor = getattr(pav, campo)
            if valor is not None:
                yield Linha(andar, "", "Andar", andar, _campo(campo), valor)
        paredes = {p.id: p for p in pav.paredes}
        for p in pav.paredes:
            for caminho, m in medidas_em(p):
                yield Linha(andar, _lados(nomes, p), "Parede", p.id, _campo(caminho), m)
        for a in pav.aberturas:
            dono = paredes.get(a.parede)
            lados = _lados(nomes, dono) if dono else ""
            for caminho, m in medidas_em(a):
                yield Linha(andar, lados, _tipo(a.tipo), a.id, _campo(caminho), m)
        for e in pav.estrutura:
            for caminho, m in medidas_em(e):
                yield Linha(andar, "", _tipo(e.tipo), e.id, _campo(caminho), m)
        for i in pav.instalacoes:
            lugar = nomes.get(getattr(i, "comodo", None) or "", "")
            for caminho, m in medidas_em(i):
                yield Linha(andar, lugar, _tipo(i.tipo), i.id, _campo(caminho), m)
        for c in pav.comodos:
            if c.id not in ids:
                continue
            for caminho, m in medidas_em(c):
                yield Linha(andar, c.nome, "Cômodo", c.nome, _campo(caminho), m)
            for movel in _moveis(carregado, c.id):
                for caminho, m in medidas_em(movel):
                    yield Linha(andar, c.nome, "Móvel", _nome_movel(movel), _campo(caminho), m)


def _moveis(carregado: ProjetoCarregado, comodo: str) -> list[Movel]:
    dados = carregado.dados_comodos.get(comodo)
    return dados.moveis if dados else []


def _nome_movel(m: Movel) -> str:
    return m.nome or m.id


def _escopo(carregado: ProjetoCarregado, comodo: str | None) -> list[tuple[Pavimento, list[str]]]:
    """Pavimentos do escopo e os cômodos de cada um (no cômodo, o pavimento recortado)."""
    if comodo is None:
        return [(p, [c.id for c in p.comodos]) for p in carregado.projeto.pavimentos]
    pav = carregado.projeto.pavimento_do_comodo(comodo)
    if pav is None:
        raise KeyError(f"cômodo '{comodo}' não existe no projeto")
    return [(geometria.recorte_do_comodo(pav, comodo), [comodo])]


class _Aba:
    """Escreve linhas numa aba, com a medida na unidade escolhida e a cor da origem."""

    def __init__(self, ws: Worksheet, unidade: Unidade) -> None:
        self.ws = ws
        self.unidade = unidade
        self.n = 1

    def celula(self, col: int, valor: Valor) -> Cell:
        cel = self.ws.cell(self.n, col)
        if isinstance(valor, Medida):
            cel.value = self.converter(valor.valor)
            cel.number_format = _FORMATO[self.unidade]
            cel.fill = CORES[valor.origem]
        else:
            cel.value = valor
            if isinstance(valor, str):
                cel.data_type = "s"  # nome que começa com "=" é texto, não fórmula
                cel.alignment = Alignment(vertical="top")
        assert isinstance(cel, Cell)
        return cel

    def converter(self, mm: float) -> float | int:
        d = _DIVISOR[self.unidade]
        return round(mm) if d == 1 else round(mm) / d

    def texto(self, texto: str, fonte: Font | None = None) -> None:
        cel = self.celula(1, texto)
        if fonte:
            cel.font = fonte
        self.n += 1

    def titulos(self, titulos: list[str]) -> None:
        for col, t in enumerate(titulos, 1):
            cel = self.ws.cell(self.n, col, t)
            cel.font = NEGRITO
            cel.fill = CABECALHO
            cel.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        self.n += 1

    def linha(self, valores: list[Valor]) -> None:
        for col, v in enumerate(valores, 1):
            self.celula(col, v)
        self.n += 1

    def secao(self, nome: str, titulos: list[str], linhas_: list[list[Valor]]) -> None:
        if not linhas_:
            return
        self.n += 1
        self.texto(nome, SECAO)
        self.titulos(titulos)
        for x in linhas_:
            self.linha(x)

    def legenda(self) -> None:
        for col, (origem, nome) in enumerate(NOME_ORIGEM.items(), 1):
            cel = self.celula(col, nome)
            cel.fill = CORES[origem]
            cel.alignment = Alignment(horizontal="center")
        self.n += 1

    def larguras(self, larguras: list[int]) -> None:
        for col, largura in enumerate(larguras, 1):
            self.ws.column_dimensions[get_column_letter(col)].width = largura


def _titulo_aba(wb: Workbook, nome: str, pavimento: str) -> str:
    """Nome válido e único: o Excel aceita 31 letras, sem ``[]:*?/\\``."""
    usados = {n.lower() for n in wb.sheetnames}
    limpo = re.sub(r"[\[\]:*?/\\]", "-", nome).strip("' ") or "Cômodo"
    titulo = limpo[:31]
    if titulo.lower() in usados:
        titulo = f"{limpo[:17]} ({pavimento[:11]})"
        titulo = re.sub(r"[\[\]:*?/\\]", "-", titulo)
    base, n = titulo, 2
    while titulo.lower() in usados:
        titulo = f"{base[:27]} {n}"
        n += 1
    return titulo


def _aba_comodo(aba: _Aba, carregado: ProjetoCarregado, pav: Pavimento, c: Comodo) -> None:
    u = aba.unidade
    recorte = geometria.recorte_do_comodo(pav, c.id)
    nomes = _nomes(pav)
    aba.texto(c.nome, TITULO)
    n = len(carregado.estimadas(c.id))
    if n:
        aba.texto(f"{AVISO_OBRA}: {n} medida(s) no chute", VERMELHO)
    aba.texto(f"Medidas em {u}. A cor diz de onde veio a medida:")
    aba.legenda()
    area = geometria.area_util_m2(pav, c)
    aba.secao(
        "Cômodo",
        ["Andar", "Tipo", "Área útil (m²)", "Pé-direito", "Rodapé", "Piso", "Teto"],
        [
            [
                pav.nome or pav.id,
                _tipo(c.tipo),
                area if area is not None else "paredes não fecham",
                c.pe_direito or pav.pe_direito,
                pav.rodape,
                revestimentos.descricao(c.revestimento_piso) if c.revestimento_piso else c.piso,
                revestimentos.descricao(c.forro) if c.forro else c.teto,
            ]
        ],
    )
    aba.secao(
        "Paredes",
        [
            "Parede",
            "Entre",
            f"Comprimento pelo eixo ({u})",
            "Espessura",
            "Altura",
            f"Início x ({u})",
            f"Início y ({u})",
            f"Fim x ({u})",
            f"Fim y ({u})",
        ],
        [
            [
                p.id,
                _lados(nomes, p),
                aba.converter(geometria.comprimento(p)),
                p.espessura,
                p.altura or c.pe_direito or pav.pe_direito,
                *(aba.converter(v) for v in (*p.inicio, *p.fim)),
            ]
            for p in recorte.paredes
        ],
    )
    aba.secao(
        "Portas e janelas",
        ["Nome", "Tipo", "Parede", "Largura", "Altura", "Peitoril", "Do início da parede", "Liga"],
        [
            [
                a.id,
                _tipo(a.tipo),
                a.parede,
                a.largura,
                a.altura,
                None if isinstance(a, Porta) else a.peitoril,
                a.distancia_inicio,
                f"{nomes.get(a.de, a.de)} | {nomes.get(a.para, a.para)}"
                if isinstance(a, Porta)
                else None,
            ]
            for a in recorte.aberturas
        ],
    )
    aba.secao(
        "Tomadas, água e luz",
        ["Nome", "Tipo", "Altura do piso", f"x ({u})", f"y ({u})"],
        [
            [i.id, _tipo(i.tipo), i.altura, *(aba.converter(v) for v in i.posicao)]
            for i in recorte.instalacoes
            if isinstance(i, PontoInstalacao)
        ],
    )
    aba.secao(
        "Estrutura",
        ["Nome", "Tipo", "Medida", "Valor"],
        [
            [e.id, _tipo(e.tipo), _campo(caminho), m]
            for e in recorte.estrutura
            for caminho, m in medidas_em(e)
        ],
    )
    aba.secao(
        "Móveis",
        [
            "Móvel",
            "Tipo",
            "Largura",
            "Profundidade",
            "Altura",
            "Do piso até a base",
            f"Centro x ({u})",
            f"Centro y ({u})",
            "Giro (graus)",
        ],
        [
            [
                _nome_movel(m),
                _tipo_movel(m),
                m.largura,
                m.profundidade,
                m.altura,
                m.elevacao,
                *(aba.converter(v) for v in m.centro),
                m.rotacao,
            ]
            for m in _moveis(carregado, c.id)
        ],
    )
    aba.larguras([34, 24, 18, 16, 16, 18, 20, 20, 14])


def montar_medidas(
    carregado: ProjetoCarregado,
    comodo: str | None = None,
    unidade: Unidade = "mm",
    data: date | None = None,
) -> Workbook:
    """Planilha da casa toda ou de um cômodo. ``KeyError`` se o cômodo não existir."""
    escopo = _escopo(carregado, comodo)
    todas = list(linhas(carregado, comodo))
    data = data or date.today()
    chutes = [x for x in todas if x.medida.estimada]

    wb = Workbook()
    wb.properties.creator = "interiores"
    wb.properties.created = wb.properties.modified = datetime(data.year, data.month, data.day)

    ws = wb.active
    assert isinstance(ws, Worksheet)
    ws.title = "Resumo"
    aba = _Aba(ws, unidade)
    aba.texto(f"Medidas — {carregado.projeto.projeto}", TITULO)
    if chutes:
        aba.texto(f"{AVISO_OBRA}: {len(chutes)} medida(s) no chute", VERMELHO)
    aba.texto(f"Gerada em {data:%d/%m/%Y} · projeto {carregado.hash_curto} · medidas em {unidade}")
    contas = Counter(x.medida.origem for x in todas)
    aba.secao(
        "De onde vieram as medidas",
        ["Origem", "Quantas"],
        [[nome, contas[o]] for o, nome in NOME_ORIGEM.items()] + [["Total", len(todas)]],
    )
    reais = {p.id: p for p in carregado.projeto.pavimentos}
    comodos = [(reais[p.id], c) for p, ids in escopo for c in p.comodos if c.id in ids]
    aba.secao(
        "Cômodos",
        ["Cômodo", "Andar", "Área útil (m²)", "Pé-direito", "Móveis", "Medidas no chute"],
        [
            [
                c.nome,
                p.nome or p.id,
                area if (area := geometria.area_util_m2(p, c)) is not None else "não fecha",
                c.pe_direito or p.pe_direito,
                len(_moveis(carregado, c.id)),
                len(carregado.estimadas(c.id)),
            ]
            for p, c in comodos
        ],
    )
    aba.n += 1
    aba.texto("A parede entre dois cômodos conta nos dois; no total, uma vez só.")
    aba.larguras([30, 18, 16, 14, 12, 18])

    for p, c in comodos:
        ws = wb.create_sheet(_titulo_aba(wb, c.nome, p.nome or p.id))
        _aba_comodo(_Aba(ws, unidade), carregado, p, c)

    if any(c.revestimento_piso or c.revestimentos or c.forro for _, c in comodos):
        ws = wb.create_sheet(_titulo_aba(wb, "Pisos e forros", "lista"))
        _aba_acabamentos(_Aba(ws, unidade), carregado, comodos)
    _aba_lista(_Aba(wb.create_sheet(_titulo_aba(wb, "Todas as medidas", "lista")), unidade), todas)
    if chutes:
        ws = wb.create_sheet(_titulo_aba(wb, "Falta medir", "lista"))
        _aba_lista(_Aba(ws, unidade), chutes, medir=True)
    return wb


def _aba_acabamentos(
    aba: _Aba, carregado: ProjetoCarregado, comodos: list[tuple[Pavimento, Comodo]]
) -> None:
    """O que comprar de piso, cerâmica e forro em cada andar e onde vai cada um."""
    aba.texto("Pisos, revestimentos e forros", TITULO)
    aba.texto("A quantidade para comprar já tem a sobra dos cortes e das quebras.")
    for pav in {p.id: p for p, _ in comodos}.values():
        ids = {c.id for _, c in comodos}
        so_estes = pav.model_copy(update={"comodos": [c for c in pav.comodos if c.id in ids]})
        q = revestimentos.quantidades(so_estes, carregado.regras)
        nomes = _nomes(pav)
        aba.secao(
            f"Comprar · {pav.nome or pav.id}",
            [
                "Produto", "Cor", "No lugar (m²)", "Comprar (m²)", "Peças", "Caixas",
                "m² por caixa", "Onde",
            ],
            [
                [
                    x.produto, x.cor, round(x.area_m2, 2), round(x.comprar_m2, 2),
                    x.pecas, x.caixas,
                    f"{x.caixa_m2:.2f} (estimado: veja o rótulo)".replace(".", ",")
                    if x.caixa_m2 and x.caixa_estimada else x.caixa_m2,
                    ", ".join(x.onde),
                ]
                for x in q.compras
            ],
        )  # fmt: skip
        aba.secao(
            f"Por cômodo · {pav.nome or pav.id}",
            ["Cômodo", "Onde", "Área (m²)", "Sobra (%)", "Comprar (m²)", "Produto", "Cor"],
            [
                [
                    nomes[i.comodo], i.onde, round(i.area_m2, 2), i.sobra, round(i.comprar_m2, 2),
                    i.produto, i.cor,
                ]
                for i in q.itens
            ],
        )  # fmt: skip
    aba.larguras([40, 24, 16, 16, 16, 30, 32, 40])


def _aba_lista(aba: _Aba, itens: list[Linha], medir: bool = False) -> None:
    """Uma medida por linha, com filtro no cabeçalho; ``medir``: coluna para preencher."""
    valor = f"Valor ({aba.unidade})"
    titulos = ["Andar", "Cômodo", "O quê", "Nome", "Medida", valor]
    titulos += [f"Medi com a trena ({aba.unidade})"] if medir else ["Origem", "Data"]
    aba.titulos([*titulos, "Observação"])
    for x in itens:
        m = x.medida
        fim: list[Valor] = (
            [None] if medir else [NOME_ORIGEM[m.origem], f"{m.data:%d/%m/%Y}" if m.data else None]
        )
        aba.linha([x.pavimento, x.comodo, x.grupo, x.item, x.campo, m, *fim, m.obs])
    aba.ws.freeze_panes = "A2"
    aba.ws.auto_filter.ref = aba.ws.dimensions
    if medir:  # para imprimir e levar
        aba.ws.page_setup.orientation = "landscape"
        aba.ws.page_setup.fitToHeight = 0
        aba.ws.sheet_properties.pageSetUpPr.fitToPage = True
        aba.ws.print_title_rows = "1:1"
    aba.larguras([18, 26, 16, 34, 34, 13, 20 if medir else 14, *([] if medir else [12]), 50])
