"""Referência por foto: o que a foto diz (paleta, análise da IA) virando escolhas no projeto.

Só regras, sem imagem nem serviço externo: a paleta chega pronta (``interiores_relatorios``
tira da foto) e a análise chega como :class:`AnaliseFoto` (a API pede à IA de visão nesse
formato). Daqui sai uma :class:`~interiores_core.modelo.Variacao` de cores parecida com a
foto e sugestões para os móveis do cômodo (acabamento, puxador, pés). Nada é aplicado
sozinho: quem decide é a pessoa, na tela.
"""

from __future__ import annotations

import colorsys
from collections.abc import Iterable
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from interiores_core.acabamentos import ACABAMENTOS, PES, PUXADORES, opcoes_do_movel
from interiores_core.catalogo import CATALOGO
from interiores_core.modelo import AcabamentoMovel, Cor, CoresVariacao, Movel, Variacao

Puxador = Literal["barra", "botao", "perfil", "cava"]
Pes = Literal["quadrado", "palito", "metalico", "rodape"]


class _Modelo(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CorDaFoto(_Modelo):
    """Uma cor da paleta e quanto da foto ela ocupa."""

    cor: Cor
    fracao: float = Field(ge=0, le=1)


class CoresDaFoto(_Modelo):
    """Cores das superfícies como a IA as vê na foto (sem valor = não dá para dizer)."""

    parede: Cor | None = None
    piso: Cor | None = None
    teto: Cor | None = None


class MovelDaFoto(_Modelo):
    """Um móvel reconhecido na foto, nos termos do catálogo do projeto."""

    tipo: str = Field(description="Tipo do catálogo de móveis (ou 'outro').")
    descricao: str = Field(description="Como ele é, em poucas palavras.")
    cor: Cor | None = None
    acabamento: AcabamentoMovel | None = None
    puxador: Puxador | None = None
    pes: Pes | None = None


class AnaliseFoto(_Modelo):
    """O que a IA de visão leu da foto de referência."""

    estilo: str = Field(description="Estilo em poucas palavras (ex.: escandinavo, industrial).")
    descricao: str = Field(description="Uma ou duas frases sobre o ambiente da foto.")
    cores: CoresDaFoto
    materiais: list[str] = Field(description="Materiais e acabamentos que aparecem.")
    moveis: list[MovelDaFoto]


class Sugestao(_Modelo):
    """Trocar um campo de um móvel do cômodo para ficar como na foto."""

    movel: str
    nome_movel: str
    campo: Literal["acabamento", "puxador", "pes"]
    valor: str
    nome_valor: str
    """Como a tela mostra o valor ("Madeira escura")."""
    motivo: str


# ------------------------------------------------------------------ paleta → variação


def _hls(cor: str) -> tuple[float, float, float]:
    r, g, b = (int(cor[i : i + 2], 16) / 255 for i in (1, 3, 5))
    return colorsys.rgb_to_hls(r, g, b)


def _amadeirada(cor: str) -> bool:
    """Tom de madeira/terra: laranja-marrom, nem apagado nem muito claro."""
    h, luz, s = _hls(cor)
    return 15 / 360 <= h <= 50 / 360 and s >= 0.2 and 0.15 <= luz <= 0.7


def cores_da_paleta(paleta: Iterable[CorDaFoto]) -> CoresDaFoto:
    """Onde cada cor da paleta provavelmente está: teto = a mais clara; parede = a clara que
    mais aparece (fora o teto); piso = a amadeirada que mais aparece, senão a escura que mais
    aparece. É um chute de bom senso (a foto não diz o que é cada pixel)."""
    cores = sorted(paleta, key=lambda c: -c.fracao)
    if not cores:
        return CoresDaFoto()
    teto = max(cores, key=lambda c: _hls(c.cor)[1])
    claras = [c for c in cores if c is not teto and _hls(c.cor)[1] >= 0.55]
    parede = claras[0] if claras else next((c for c in cores if c is not teto), teto)
    resto = [c for c in cores if c not in (teto, parede)]
    madeira = [c for c in resto if _amadeirada(c.cor)]
    piso = madeira[0] if madeira else min(resto, key=lambda c: _hls(c.cor)[1], default=None)
    return CoresDaFoto(parede=parede.cor, teto=teto.cor, piso=piso.cor if piso else None)


def variacao_da_foto(
    comodo: str,
    nome: str,
    cores: CoresDaFoto,
    moveis_da_foto: Iterable[MovelDaFoto] = (),
    moveis_do_comodo: Iterable[Movel] = (),
    descricao: str | None = None,
) -> Variacao:
    """Variação com as cores da foto: paredes, piso e teto; e, se a IA reconheceu um móvel
    de um tipo que o cômodo tem, a cor dele (por tipo)."""
    tipos = {m.tipo for m in moveis_do_comodo}
    por_tipo = {m.tipo: m.cor for m in moveis_da_foto if m.cor and m.tipo in tipos}
    return Variacao(
        schema_version=1,
        comodo=comodo,
        nome=nome,
        descricao=descricao,
        cores=CoresVariacao(parede=cores.parede, piso=cores.piso, teto=cores.teto, moveis=por_tipo),
    )


# ------------------------------------------------------------------ análise → sugestões

_NOMES = {"acabamento": {k: a.nome for k, a in ACABAMENTOS.items()}, "puxador": PUXADORES,
          "pes": PES}  # fmt: skip


def sugestoes(moveis_do_comodo: Iterable[Movel], analise: AnaliseFoto) -> list[Sugestao]:
    """Para cada móvel do cômodo de um tipo que aparece na foto: acabamento, puxador e pés
    como os da foto, quando fazem sentido nele e são diferentes do que ele tem."""
    da_foto: dict[str, MovelDaFoto] = {}
    for m in analise.moveis:
        da_foto.setdefault(m.tipo, m)
    saida: list[Sugestao] = []
    for movel in moveis_do_comodo:
        foto = da_foto.get(movel.tipo)
        if foto is None:
            continue
        cabe = opcoes_do_movel(movel)
        item = CATALOGO.get(movel.tipo)
        nome = movel.nome or (item.nome if item else movel.id)
        campos: tuple[Literal["acabamento", "puxador", "pes"], ...] = (
            "acabamento",
            "puxador",
            "pes",
        )
        for campo in campos:
            valor = getattr(foto, campo)
            if valor is None or campo not in cabe or getattr(movel, campo) == valor:
                continue
            saida.append(
                Sugestao(
                    movel=movel.id,
                    nome_movel=nome,
                    campo=campo,
                    valor=valor,
                    nome_valor=_NOMES[campo].get(valor, valor),
                    motivo=f"na foto: {foto.descricao}",
                )
            )
    return saida


def opcoes_para_a_ia() -> dict[str, list[str]]:
    """O vocabulário do projeto que a IA usa na resposta (tipos de móvel e escolhas)."""
    return {
        "tipos_de_movel": sorted(CATALOGO),
        "acabamentos": list(ACABAMENTOS),
        "puxadores": list(PUXADORES),
        "pes": list(PES),
    }
