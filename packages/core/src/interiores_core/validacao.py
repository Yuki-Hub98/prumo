"""Validação estrutural do projeto (consistência entre paredes, aberturas e cômodos).

Erros de formato (campo faltando, medida com decimal, origem inválida) já são barrados
pelo pydantic ao carregar. Aqui ficam as regras que dependem de mais de um elemento.
As checagens de ergonomia (passagem, cama, guarda-roupa...) ficam em ``regras/`` e
``tipos/``.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from enum import StrEnum
from itertools import combinations, pairwise
from typing import Any

from pydantic import BaseModel, ConfigDict
from shapely import LineString, Point, Polygon

from interiores_core import catalogo, geometria
from interiores_core.modelo import (
    ALTURA_GUARDA_CORPO_PADRAO,
    EXTERNO,
    Comodo,
    DadosComodo,
    Instalacao,
    Janela,
    Laje,
    Movel,
    Parede,
    Pavimento,
    PontoInstalacao,
    Porta,
    Projeto,
)

ESPESSURA_EMBUTIDA = 100
"""Parede mais fina que isso (mm) não costuma comportar o kit de porta embutida."""


class Severidade(StrEnum):
    ERRO = "erro"
    """Bloqueia "pronto para marceneiro"."""
    AVISO = "aviso"
    INFO = "info"


class Problema(BaseModel):
    model_config = ConfigDict(frozen=True)

    severidade: Severidade
    codigo: str
    mensagem: str
    pavimento: str | None = None
    comodo: str | None = None
    elemento: str | None = None
    posicao: tuple[int, int] | None = None
    regiao: list[tuple[int, int]] | None = None
    """Contorno da área com problema (para desenhar na camada RESTRICAO)."""

    def __str__(self) -> str:
        onde = " · ".join(
            x
            for x in (
                self.pavimento,
                self.comodo,
                self.elemento,
                f"({self.posicao[0]}, {self.posicao[1]})" if self.posicao else None,
            )
            if x
        )
        return f"[{self.severidade}] {self.codigo}: {self.mensagem}" + (
            f" — {onde}" if onde else ""
        )


ORDEM_SEVERIDADE = {Severidade.ERRO: 0, Severidade.AVISO: 1, Severidade.INFO: 2}


def _meio(p: Parede) -> tuple[int, int]:
    return (round((p.inicio[0] + p.fim[0]) / 2), round((p.inicio[1] + p.fim[1]) / 2))


def _repetidos(ids: Iterable[str]) -> list[str]:
    return sorted(i for i, n in Counter(ids).items() if n > 1)


def _colineares(a: Parede, b: Parede) -> bool:
    (ax0, ay0), (ax1, ay1) = a.inicio, a.fim
    dx, dy = ax1 - ax0, ay1 - ay0
    return all((x - ax0) * dy - (y - ay0) * dx == 0 for x, y in (b.inicio, b.fim))


class _Validador:
    def __init__(self, projeto: Projeto) -> None:
        self.projeto = projeto
        self.problemas: list[Problema] = []
        self.ids_comodos = {c.id for pav in projeto.pavimentos for c in pav.comodos}

    def add(self, severidade: Severidade, codigo: str, mensagem: str, **onde: Any) -> None:
        self.problemas.append(
            Problema(severidade=severidade, codigo=codigo, mensagem=mensagem, **onde)
        )

    # ------------------------------------------------------------ projeto

    def projeto_inteiro(self) -> None:
        for rep in _repetidos(p.id for p in self.projeto.pavimentos):
            self.add(Severidade.ERRO, "id_duplicado", f"pavimento '{rep}' repetido")
        todos = [c.id for pav in self.projeto.pavimentos for c in pav.comodos]
        for rep in _repetidos(todos):
            self.add(
                Severidade.ERRO,
                "id_duplicado",
                f"cômodo '{rep}' repetido (ids de cômodo são únicos no projeto)",
                comodo=rep,
            )
        for pav in self.projeto.pavimentos:
            self.pavimento(pav)

    # ------------------------------------------------------------ pavimento

    def pavimento(self, pav: Pavimento) -> None:
        for nome, ids in (
            ("parede", [p.id for p in pav.paredes]),
            ("abertura", [a.id for a in pav.vaos()]),  # envidraçamento também é vão
            ("estrutura", [e.id for e in pav.estrutura]),
            ("instalação", [i.id for i in pav.instalacoes]),
        ):
            for rep in _repetidos(ids):
                self.add(
                    Severidade.ERRO,
                    "id_duplicado",
                    f"{nome} '{rep}' repetida",
                    pavimento=pav.id,
                    elemento=rep,
                )
        self.paredes(pav)
        for comodo in pav.comodos:
            self.comodo(pav, comodo)
        self.aberturas(pav)
        self.instalacoes(pav)
        self.estrutura(pav)
        if not pav.estrutura:
            self.add(
                Severidade.INFO,
                "sem_estrutura",
                "nenhum pilar, viga ou laje informado — confirme se não há",
                pavimento=pav.id,
            )
        if pav.rodape is None:
            self.add(
                Severidade.INFO, "sem_rodape", "altura do rodapé não informada", pavimento=pav.id
            )

    def estrutura(self, pav: Pavimento) -> None:
        """Laje com contorno que se cruza, furo fora da laje, lajes sobrepostas; viga sem
        comprimento."""
        lajes: list[tuple[str, Polygon]] = []
        for e in pav.estrutura:
            if isinstance(e, Laje):
                if e.contorno and not Polygon(e.contorno).is_valid:
                    self.add(Severidade.ERRO, "laje_invalida",
                             f"laje '{e.id}': o contorno se cruza", pavimento=pav.id,
                             elemento=e.id, regiao=list(e.contorno))  # fmt: skip
                g = geometria.poligono_estrutura(pav, e)
                if g is None:
                    self.add(Severidade.AVISO, "laje_sem_contorno",
                             f"laje '{e.id}' sem contorno e o pavimento não tem paredes",
                             pavimento=pav.id, elemento=e.id)  # fmt: skip
                    continue
                base = Polygon(e.contorno) if e.contorno else geometria.contorno_pavimento(pav)
                for furo in e.furos:
                    if base is not None and base.is_valid and not base.contains(Polygon(furo)):
                        self.add(Severidade.AVISO, "furo_fora_da_laje",
                                 f"laje '{e.id}': furo passa da borda da laje",
                                 pavimento=pav.id, elemento=e.id, regiao=list(furo))  # fmt: skip
                if g.is_valid:
                    lajes.append((e.id, g))
            elif e.tipo == "viga" and e.inicio == e.fim:
                self.add(Severidade.ERRO, "viga_sem_comprimento",
                         f"viga '{e.id}' com início igual ao fim", pavimento=pav.id,
                         elemento=e.id, posicao=e.inicio)  # fmt: skip
        for (a, ga), (b, gb) in combinations(lajes, 2):
            if ga.intersection(gb).area > 1000:  # mais que 1 mm × 1000 mm
                self.add(Severidade.AVISO, "lajes_sobrepostas",
                         f"lajes '{a}' e '{b}' se sobrepõem", pavimento=pav.id,
                         elemento=a)  # fmt: skip

    def paredes(self, pav: Pavimento) -> None:
        validas = [p for p in pav.paredes if geometria.comprimento(p) > 0]
        for p in pav.paredes:
            if geometria.comprimento(p) == 0:
                self.add(
                    Severidade.ERRO,
                    "parede_nula",
                    "início e fim da parede coincidem",
                    pavimento=pav.id,
                    elemento=p.id,
                    posicao=p.inicio,
                )
            if p.lado_a == p.lado_b:
                self.add(
                    Severidade.ERRO,
                    "parede_lados_iguais",
                    f"lado_a e lado_b são o mesmo ('{p.lado_a}')",
                    pavimento=pav.id,
                    elemento=p.id,
                    posicao=_meio(p),
                )
            for lado in (p.lado_a, p.lado_b):
                if lado != EXTERNO and lado not in self.ids_comodos:
                    self.add(
                        Severidade.ERRO,
                        "lado_inexistente",
                        f"lado aponta para cômodo inexistente '{lado}'",
                        pavimento=pav.id,
                        elemento=p.id,
                        posicao=_meio(p),
                    )
        for i, a in enumerate(validas):
            for b in validas[i + 1 :]:
                if not _colineares(a, b):
                    continue
                comum = geometria.eixo(a).intersection(geometria.eixo(b))
                if comum.length > 0:
                    self.add(
                        Severidade.ERRO,
                        "paredes_sobrepostas",
                        f"paredes '{a.id}' e '{b.id}' se sobrepõem no mesmo eixo",
                        pavimento=pav.id,
                        elemento=f"{a.id},{b.id}",
                        posicao=_meio(a),
                    )
                elif not comum.is_empty and a.espessura.valor != b.espessura.valor:
                    self.add(
                        Severidade.ERRO,
                        "espessura_divergente",
                        f"paredes '{a.id}' ({a.espessura.valor} mm) e '{b.id}' "
                        f"({b.espessura.valor} mm) continuam no mesmo eixo com espessuras"
                        " diferentes",
                        pavimento=pav.id,
                        elemento=f"{a.id},{b.id}",
                        posicao=(round(comum.centroid.x), round(comum.centroid.y)),
                    )

    # ------------------------------------------------------------ cômodos

    def comodo(self, pav: Pavimento, comodo: Comodo) -> None:
        onde = {"pavimento": pav.id, "comodo": comodo.id}
        faltando = [pid for pid in comodo.paredes if pav.parede(pid) is None]
        for pid in faltando:
            self.add(
                Severidade.ERRO,
                "parede_inexistente",
                f"cômodo referencia parede inexistente '{pid}'",
                elemento=pid,
                **onde,
            )
        for rep in _repetidos(comodo.paredes):
            self.add(
                Severidade.ERRO,
                "parede_repetida",
                f"parede '{rep}' listada duas vezes",
                elemento=rep,
                **onde,
            )
        for p in pav.paredes:
            lista = p.id in comodo.paredes
            lado = comodo.id in (p.lado_a, p.lado_b)
            if lista and not lado:
                self.add(
                    Severidade.ERRO,
                    "lado_inconsistente",
                    f"cômodo lista a parede '{p.id}', mas ela não tem o cômodo em lado_a/lado_b",
                    elemento=p.id,
                    posicao=_meio(p),
                    **onde,
                )
            elif lado and not lista:
                self.add(
                    Severidade.ERRO,
                    "lado_inconsistente",
                    f"parede '{p.id}' diz delimitar o cômodo, mas ele não a lista",
                    elemento=p.id,
                    posicao=_meio(p),
                    **onde,
                )
        if faltando:
            return
        poligono = geometria.poligono_eixo(pav, comodo)
        if poligono is None:
            self.add(
                Severidade.ERRO,
                "comodo_nao_fechado",
                "as paredes do cômodo não formam um contorno fechado único",
                **onde,
            )
            return
        for pid in comodo.paredes:
            parede = pav.parede(pid)
            assert parede is not None
            for nome_lado, valor in (("a", parede.lado_a), ("b", parede.lado_b)):
                dentro = poligono.contains(geometria.ponto_ao_lado(parede, nome_lado))
                if valor == comodo.id and not dentro:
                    self.add(
                        Severidade.ERRO,
                        "lado_trocado",
                        f"parede '{parede.id}': o cômodo está do outro lado (troque lado_a/lado_b"
                        " ou inverta início/fim; lado_a = esquerda de quem anda do início ao fim)",
                        elemento=parede.id,
                        posicao=_meio(parede),
                        **onde,
                    )
        portas = [a for a in pav.aberturas if isinstance(a, Porta) and comodo.id in (a.de, a.para)]
        if not portas:
            self.add(Severidade.AVISO, "comodo_sem_porta", "cômodo sem porta (inacessível)", **onde)

    # ------------------------------------------------------------ aberturas

    def aberturas(self, pav: Pavimento) -> None:
        self.sacadas_abertas(pav)
        por_parede: dict[str, list[tuple[int, int, str]]] = {}
        for ab in pav.vaos():
            onde = {"pavimento": pav.id, "elemento": ab.id}
            p = pav.parede(ab.parede)
            if p is None:
                self.add(
                    Severidade.ERRO,
                    "parede_inexistente",
                    f"abertura em parede inexistente '{ab.parede}'",
                    **onde,
                )
                continue
            ini = ab.distancia_inicio.valor
            fim = ini + ab.largura.valor
            if fim > geometria.comprimento(p):
                self.add(
                    Severidade.ERRO,
                    "abertura_fora_da_parede",
                    f"vão vai até {fim} mm, mas a parede '{p.id}' tem "
                    f"{round(geometria.comprimento(p))} mm",
                    posicao=_meio(p),
                    **onde,
                )
            por_parede.setdefault(p.id, []).append((ini, fim, ab.id))
            limite = (p.altura or pav.pe_direito).valor
            topo = ab.altura.valor + (ab.peitoril.valor if isinstance(ab, Janela) else 0)
            if topo > limite:
                self.add(
                    Severidade.ERRO,
                    "abertura_acima_do_teto",
                    f"topo do vão a {topo} mm, acima da altura da parede ({limite} mm)",
                    posicao=_meio(p),
                    **onde,
                )
            if isinstance(ab, Porta):
                self.porta(pav, ab, p)
        for pid, vaos in por_parede.items():
            vaos.sort()
            for (_, fim_a, id_a), (ini_b, _, id_b) in pairwise(vaos):
                if ini_b < fim_a:
                    self.add(
                        Severidade.ERRO,
                        "aberturas_sobrepostas",
                        f"aberturas '{id_a}' e '{id_b}' se sobrepõem na parede '{pid}'",
                        pavimento=pav.id,
                        elemento=f"{id_a},{id_b}",
                    )

    def sacadas_abertas(self, pav: Pavimento) -> None:
        """Sacada aberta (sem vidro em cima): o guarda-corpo é a única proteção contra queda."""
        for ab in pav.vaos():
            e = pav.envidracamento(ab.id)
            if e is None or e.em_cima != "aberto":
                continue
            onde = {"pavimento": pav.id, "elemento": e.id}
            if e.guarda_corpo == "nenhum":
                self.add(Severidade.AVISO, "sacada_sem_guarda_corpo",
                         f"sacada aberta '{e.id}' sem guarda-corpo: vão livre até o piso",
                         **onde)  # fmt: skip
            elif e.altura_base < ALTURA_GUARDA_CORPO_PADRAO:
                self.add(Severidade.AVISO, "guarda_corpo_baixo",
                         f"guarda-corpo da sacada aberta '{e.id}' com {e.altura_base} mm, "
                         f"abaixo de {ALTURA_GUARDA_CORPO_PADRAO} mm", **onde)  # fmt: skip

    def porta(self, pav: Pavimento, porta: Porta, parede: Parede) -> None:
        onde = {"pavimento": pav.id, "elemento": porta.id, "posicao": _meio(parede)}
        if {porta.de, porta.para} != {parede.lado_a, parede.lado_b}:
            self.add(
                Severidade.ERRO,
                "porta_lados",
                f"porta liga '{porta.de}' → '{porta.para}', mas a parede '{parede.id}' separa "
                f"'{parede.lado_a}' e '{parede.lado_b}'",
                **onde,
            )
        if porta.folha == "embutida":
            self.embutida(pav, porta, parede, onde)
        if porta.folha == "correr_central":
            self.correr_central(pav, porta, parede, onde)
        if porta.folha == "pivotante" and porta.pivo and porta.pivo.valor > porta.largura.valor / 2:
            self.add(
                Severidade.AVISO,
                "porta_pivo",
                f"pivô a {porta.pivo.valor} mm passa da metade da porta: "
                f"usando {porta.largura.valor // 2} mm",
                **onde,
            )
        if porta.folha in ("giro", "camarao", "pivotante"):
            nome = {"giro": "de giro", "camarao": "camarão", "pivotante": "pivotante"}[porta.folha]
            if porta.abre_para not in (porta.de, porta.para):
                self.add(
                    Severidade.ERRO,
                    "porta_sentido",
                    f"porta {nome} precisa de 'abre_para' igual a 'de' ou 'para'",
                    **onde,
                )
            if porta.dobradica is None:
                self.add(
                    Severidade.ERRO,
                    "porta_dobradica",
                    f"porta {nome} precisa de 'dobradica' (inicio|fim)",
                    **onde,
                )

    def correr_central(
        self, pav: Pavimento, porta: Porta, parede: Parede, onde: dict[str, Any]
    ) -> None:
        """As duas folhas abrem uma para cada lado: cada uma corre meia largura por cima da
        parede, que precisa estar lá (sem fim de parede nem outro vão no caminho)."""
        d0 = porta.distancia_inicio.valor
        d1 = d0 + porta.largura.valor
        antes, depois = 0.0, geometria.comprimento(parede)
        for outra in pav.vaos():
            if outra.id == porta.id or outra.parede != parede.id:
                continue
            o0 = outra.distancia_inicio.valor
            o1 = o0 + outra.largura.valor
            if o1 <= d0:
                antes = max(antes, o1)
            elif o0 >= d1:
                depois = min(depois, o0)
        folha = porta.largura.valor / 2
        for lado, livre in (("início", d0 - antes), ("fim", depois - d1)):
            if livre < folha - 10:
                self.add(Severidade.AVISO, "porta_correr_sem_parede",
                         f"porta de correr que abre no meio: a folha do lado do {lado} corre "
                         f"{folha:.0f} mm por cima da parede, mas só há {max(livre, 0):.0f} mm",
                         **onde)  # fmt: skip

    def embutida(self, pav: Pavimento, porta: Porta, parede: Parede, onde: dict[str, Any]) -> None:
        """A folha embutida precisa de parede livre ao lado do vão: sem fim de parede, sem
        outra abertura e (aviso) sem tomada ou cano embutido no caminho dela."""
        bolso = geometria.bolso_porta(pav, porta)
        if bolso is None:
            return
        if not geometria.corpo(parede).buffer(1).contains(bolso):
            self.add(Severidade.ERRO, "porta_embutida_sem_parede",
                     "porta embutida: a parede acaba antes de a folha entrar toda "
                     f"({porta.largura.valor} mm para o lado do {porta.dobradica or 'inicio'})",
                     **onde)  # fmt: skip
        for outra in pav.vaos():
            if outra.id == porta.id or outra.parede != parede.id:
                continue
            d0, d1 = (
                outra.distancia_inicio.valor,
                outra.distancia_inicio.valor + outra.largura.valor,
            )
            u, _ = geometria.direcao(parede)
            a = (parede.inicio[0] + u[0] * d0, parede.inicio[1] + u[1] * d0)
            b = (parede.inicio[0] + u[0] * d1, parede.inicio[1] + u[1] * d1)
            if bolso.intersection(LineString([a, b])).length > 1:
                msg = f"porta embutida: a folha entra onde está '{outra.id}'"
                self.add(Severidade.ERRO, "porta_embutida_abertura", msg, **onde)
        for i in pav.instalacoes:
            no_caminho = (
                isinstance(i, PontoInstalacao) and i.parede == parede.id
                and bolso.buffer(1).contains(Point(i.posicao))
            ) or (not isinstance(i, PontoInstalacao) and i.embutido
                  and LineString(i.caminho).intersects(bolso))  # fmt: skip
            if no_caminho:
                self.add(Severidade.AVISO, "porta_embutida_instalacao",
                         f"porta embutida: '{i.id}' fica onde a folha corre (mude de lugar)",
                         **onde)  # fmt: skip
        if parede.espessura.valor < ESPESSURA_EMBUTIDA:
            self.add(Severidade.AVISO, "porta_embutida_parede_fina",
                     f"porta embutida em parede de {parede.espessura.valor} mm: o kit costuma "
                     f"pedir ao menos {ESPESSURA_EMBUTIDA} mm", **onde)  # fmt: skip

    # ------------------------------------------------------------ instalações

    def instalacoes(self, pav: Pavimento) -> None:
        for inst in pav.instalacoes:
            onde: dict[str, Any] = {"pavimento": pav.id, "elemento": inst.id}
            if isinstance(inst, PontoInstalacao):
                onde["posicao"] = inst.posicao
                if inst.parede is not None and pav.parede(inst.parede) is None:
                    self.add(
                        Severidade.ERRO,
                        "parede_inexistente",
                        f"instalação em parede inexistente '{inst.parede}'",
                        **onde,
                    )
                self.lado_da_instalacao(pav, inst, onde)
                self.instalacao_no_vao(pav, inst, onde)
            limite = self.pe_direito_em(pav, inst)
            if inst.altura.valor > limite:
                self.add(
                    Severidade.ERRO,
                    "instalacao_acima_do_teto",
                    f"altura {inst.altura.valor} mm acima do pé-direito ({limite} mm)",
                    **onde,
                )

    def instalacao_no_vao(
        self, pav: Pavimento, inst: PontoInstalacao, onde: dict[str, Any]
    ) -> None:
        """Ponto numa parede, mas no trecho e na altura de um vão (porta, janela ou
        envidraçamento): ali não há parede para ele."""
        parede = pav.parede(inst.parede) if inst.parede else None
        if parede is None or geometria.comprimento(parede) == 0:
            return
        u, _ = geometria.direcao(parede)
        ao_longo = (inst.posicao[0] - parede.inicio[0]) * u[0] + (
            inst.posicao[1] - parede.inicio[1]
        ) * u[1]
        z = inst.altura.valor
        for ab in pav.vaos():
            if ab.parede != parede.id:
                continue
            d0 = ab.distancia_inicio.valor
            z0 = ab.peitoril.valor if isinstance(ab, Janela) else 0
            if d0 < ao_longo < d0 + ab.largura.valor and z0 <= z <= z0 + ab.altura.valor:
                qual = "envidraçamento" if pav.envidracamento(ab.id) else ab.tipo
                self.add(Severidade.AVISO, "instalacao_no_vao",
                         f"ponto a {z} mm de altura no vão do(a) {qual} '{ab.id}': ali não "
                         "há parede", **onde)  # fmt: skip
                return

    def lado_da_instalacao(
        self, pav: Pavimento, inst: PontoInstalacao, onde: dict[str, Any]
    ) -> None:
        """``comodo`` do ponto existe, é um dos lados da parede e não falta em parede interna."""
        parede = pav.parede(inst.parede) if inst.parede else None
        lados = {parede.lado_a, parede.lado_b} - {EXTERNO} if parede else set()
        if inst.comodo is not None:
            if inst.comodo not in self.ids_comodos:
                self.add(
                    Severidade.ERRO,
                    "instalacao_comodo_invalido",
                    f"cômodo '{inst.comodo}' não existe",
                    **onde,
                )
            elif parede is not None and inst.comodo not in lados:
                self.add(
                    Severidade.ERRO,
                    "instalacao_comodo_invalido",
                    f"cômodo '{inst.comodo}' não é um dos lados da parede '{parede.id}'",
                    **onde,
                )
        elif len(lados) == 2:
            self.add(
                Severidade.AVISO,
                "instalacao_lado_indefinido",
                f"ponto na parede '{parede.id if parede else ''}' entre "
                f"{' e '.join(sorted(lados))}: informe `comodo` para saber de que lado fica",
                **onde,
            )

    @staticmethod
    def pe_direito_em(pav: Pavimento, inst: Instalacao) -> int:
        """Maior pé-direito dos cômodos que a instalação toca (o do pavimento se nenhum)."""
        geom = (
            Point(inst.posicao) if isinstance(inst, PontoInstalacao) else LineString(inst.caminho)
        )
        alturas = [pav.pe_direito.valor]
        for comodo in pav.comodos:
            if comodo.pe_direito is None:
                continue
            poligono = geometria.poligono_eixo(pav, comodo)
            if poligono is not None and poligono.intersects(geom):
                alturas.append(comodo.pe_direito.valor)
        return max(alturas)

    # ------------------------------------------------------------ comodos/*.json

    def dados_comodos(self, dados: Mapping[str, DadosComodo]) -> None:
        for nome, d in dados.items():
            if d.comodo not in self.ids_comodos:
                self.add(
                    Severidade.ERRO,
                    "dados_de_comodo_inexistente",
                    f"'{nome}' descreve o cômodo '{d.comodo}', que não existe no projeto",
                    comodo=d.comodo,
                )
            for rep in _repetidos(m.id for m in d.moveis):
                self.add(
                    Severidade.ERRO,
                    "id_duplicado",
                    f"móvel '{rep}' repetido",
                    comodo=d.comodo,
                    elemento=rep,
                )
            for m in d.moveis:
                self.movel_no_catalogo(d.comodo, m)

    def movel_no_catalogo(self, comodo: str, m: Movel) -> None:
        onde: dict[str, Any] = {"comodo": comodo, "elemento": m.id, "posicao": m.centro}
        item = catalogo.item_do_tipo(m.tipo)
        if item is None:
            self.add(
                Severidade.INFO,
                "movel_fora_do_catalogo",
                f"tipo '{m.tipo}' não está no catálogo: desenhado como caixa, usa só a frente",
                **onde,
            )
            return
        if m.modelo is not None and item.modelo(m.modelo) is None:
            ids = ", ".join(x.id for x in item.modelos)
            self.add(
                Severidade.AVISO,
                "modelo_desconhecido",
                f"modelo '{m.modelo}' não existe para '{m.tipo}' ({ids})",
                **onde,
            )
        if item.simbolo is catalogo.Simbolo.TELA and m.polegadas is None:
            self.add(
                Severidade.INFO,
                "tela_sem_polegadas",
                "informe `polegadas` para checar a distância de quem assiste",
                **onde,
            )


def validar(
    projeto: Projeto, dados_comodos: Mapping[str, DadosComodo] | None = None
) -> list[Problema]:
    """Roda todas as validações estruturais e devolve os problemas ordenados por severidade."""
    v = _Validador(projeto)
    v.projeto_inteiro()
    if dados_comodos:
        v.dados_comodos(dados_comodos)
    return sorted(v.problemas, key=lambda p: ORDEM_SEVERIDADE[p.severidade])
