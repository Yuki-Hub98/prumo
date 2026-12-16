"""Quem pode o quê: níveis de conta, funções do sistema, módulos e planos.

Quatro peças, da menor para a maior:

- **função** (:data:`FUNCOES`): uma página ou ação do sistema (``fotos``, ``exportar``...).
  É fixa no código, porque é o código que a protege;
- **módulo**: um pacote de funções. O admin muda o que cada um contém;
- **plano** (grátis, pro, premium): um pacote de módulos, também do admin;
- **conta**: tem um nível, um plano e ajustes só dela (módulos liberados ou bloqueados).

O **nível** diz se a pessoa pode mudar as coisas; o **plano**, com quais partes ela trabalha.
Uma coisa não dá a outra: um leitor do premium continua só olhando.

Os módulos e planos daqui são só o ponto de partida: depois valem os do banco.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Literal, get_args

Nivel = Literal["admin", "editor", "leitor"]
NIVEIS: tuple[Nivel, ...] = get_args(Nivel)

Acesso = Literal["dono", "edicao", "leitura"]
"""O que a pessoa pode num projeto: é dela, foi convidada para editar ou só para ver."""

SENHA_MINIMA = 8
SENHA_MAXIMA = 200
_LOGIN = re.compile(r"^[a-z0-9][a-z0-9._-]{1,39}$")


@dataclass(frozen=True)
class Funcao:
    nome: str
    descricao: str


FUNCOES: dict[str, Funcao] = {
    "planta": Funcao("Editar planta", "Desenhar paredes, cômodos, portas, pontos e andares"),
    "moveis": Funcao("Móveis", "Pôr, mover e mudar móveis e enfeites"),
    "cores": Funcao("Cores", "Pintar paredes e móveis e guardar variações"),
    "visor3d": Funcao("Ver em 3D", "O 3D ao vivo do cômodo, do andar e da casa"),
    "pisos": Funcao("Pisos e forros", "Piso, cerâmica, forro e o que comprar"),
    "tinta": Funcao("Lista de tinta", "Litros e latas, na tela e em planilha"),
    "estruturas": Funcao("Estruturas", "Laje, pilar, viga, escada e vidro"),
    "planejados": Funcao("Planejados", "Montar móvel por dentro, desenho e lista de corte"),
    "modelos": Funcao("Meus modelos", "Guardar móveis, portas e janelas para usar de novo"),
    "imersao": Funcao("Imersão e interagir", "Andar dentro do cômodo e abrir portas e luzes"),
    "fotos": Funcao("Fotos realistas", "Pedir imagens do cômodo e do andar"),
    "referencias": Funcao("Fotos de referência", "Subir fotos e tirar as cores delas"),
    "ia": Funcao("Análise por IA", "Ler a foto de referência com IA (custa por foto)"),
    "exportar": Funcao("Exportar", "Planilha de medidas, desenhos em PDF e DXF"),
}


@dataclass(frozen=True)
class Pacote:
    """Módulo (``itens`` = funções) ou plano (``itens`` = módulos)."""

    nome: str
    descricao: str
    itens: tuple[str, ...]


MODULOS_PADRAO: dict[str, Pacote] = {
    "essencial": Pacote(
        "Essencial", "Desenhar, mobiliar e pintar", ("planta", "moveis", "cores", "visor3d")
    ),
    "acabamentos": Pacote("Acabamentos", "Pisos, forros e tinta", ("pisos", "tinta")),
    "estruturas": Pacote("Estruturas", "Laje, pilar, viga e escada", ("estruturas",)),
    "marcenaria": Pacote("Marcenaria", "Móveis sob medida", ("planejados", "modelos")),
    "imersao": Pacote("Imersão", "Andar dentro da casa", ("imersao",)),
    "exportar": Pacote("Exportar", "Planilhas e desenhos", ("exportar",)),
    "imagens": Pacote("Imagens", "Fotos realistas e de referência", ("fotos", "referencias")),
    "ia": Pacote("IA", "Análise de fotos por IA", ("ia",)),
}

PLANO_INICIAL = "gratis"
PLANO_COMPLETO = "premium"
PLANOS_PADRAO: dict[str, Pacote] = {
    PLANO_INICIAL: Pacote("Grátis", "Para começar", ("essencial",)),
    "pro": Pacote(
        "Pro",
        "Para quem está reformando",
        ("essencial", "acabamentos", "estruturas", "marcenaria", "imersao", "exportar"),
    ),
    PLANO_COMPLETO: Pacote("Premium", "Tudo", tuple(MODULOS_PADRAO)),
}


def funcoes_liberadas(
    nivel: Nivel,
    do_plano: Iterable[str],
    liberados: Iterable[str],
    bloqueados: Iterable[str],
    modulos: Mapping[str, Iterable[str]],
) -> set[str]:
    """Funções da conta: módulos do plano, mais os liberados, menos os bloqueados.

    O admin tem todas. Função que saiu do código ou módulo apagado são ignorados.
    """
    if nivel == "admin":
        return set(FUNCOES)
    ativos = (set(do_plano) | set(liberados)) - set(bloqueados)
    return {f for m in ativos for f in modulos.get(m, ()) if f in FUNCOES}


def pode_editar(nivel: Nivel, acesso: Acesso) -> bool:
    """Leitor só olha, mesmo convidado para editar; os demais, conforme o projeto."""
    return nivel != "leitor" and acesso != "leitura"


def conferir_login(login: str) -> str:
    """O login em minúsculas, ou ``ValueError`` com o que está errado."""
    limpo = login.strip().lower()
    if not _LOGIN.match(limpo):
        raise ValueError("login: de 2 a 40 letras sem acento, números, ponto, - ou _")
    return limpo


def conferir_senha(senha: str, login: str) -> None:
    if len(senha) < SENHA_MINIMA:
        raise ValueError(f"a senha precisa de pelo menos {SENHA_MINIMA} caracteres")
    if len(senha) > SENHA_MAXIMA:
        raise ValueError(f"a senha pode ter no máximo {SENHA_MAXIMA} caracteres")
    if senha.lower() == login.lower():
        raise ValueError("a senha não pode ser igual ao login")


def conferir_itens(itens: Iterable[str], validos: Iterable[str], o_que: str) -> list[str]:
    """Sem repetidos, na ordem dos ``validos``; recusa o que não existe."""
    ordem, pedidos = list(validos), set(itens)
    if sobra := sorted(pedidos - set(ordem)):
        raise ValueError(f"{o_que} que não existe: {', '.join(sobra)}")
    return [v for v in ordem if v in pedidos]
