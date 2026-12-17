"""Porteiro da API: quem está logado e o que cada rota exige.

Toda rota passa por :func:`autorizar`, que consulta :func:`regra_da_rota`. Rota sem regra é
recusada (e um teste confere que nenhuma ficou sem): esquecer de proteger não abre nada.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Annotated, cast
from urllib.parse import urlsplit

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from interiores_api.config import Config
from interiores_banco import contas
from interiores_banco import tabelas as t
from interiores_banco.conexao import sessao as abrir_sessao
from interiores_banco.repositorio import ProjetoInexistenteError
from interiores_core.contas import FUNCOES, Acesso, Nivel, pode_editar

COOKIE = "prumo_sessao"
_LEITURA = {"GET", "HEAD", "OPTIONS"}


class SemPermissaoError(Exception):
    """Vira 401 (entrar) ou 403 (não pode), com um ``erro`` que a tela entende."""

    def __init__(self, status: int, erro: str, mensagem: str) -> None:
        super().__init__(mensagem)
        self.status, self.erro = status, erro


@dataclass(frozen=True)
class Regra:
    funcao: str | None = None
    """Função do plano que a rota usa (:data:`interiores_core.contas.FUNCOES`)."""
    admin: bool = False
    dono: bool = False
    """Só o dono do projeto (apagar, trocar o código, convidar)."""
    propria: bool = False
    """É da conta da pessoa: vale até para o leitor e com a senha provisória."""


_P = r"^/projetos/\{codigo\}"
_REGRAS: list[tuple[str, str, Regra]] = [
    # (métodos, caminho da rota, regra): vale a primeira que casar
    ("*", r"^/contas", Regra(admin=True)),
    ("*", r"^/sessao", Regra(propria=True)),
    ("GET PATCH", r"^/preferencias$", Regra(propria=True)),
    ("GET", r"^/(catalogo|ia$|modelos-)", Regra()),
    ("DELETE", r"^/modelos-", Regra()),
    ("POST", r"^/modelos-", Regra("modelos")),
    ("GET POST", r"^/projetos$", Regra()),
    ("GET", r"^/renders/", Regra()),
    ("POST DELETE", r"^/renders/", Regra("fotos")),
    ("DELETE", _P + "$", Regra(dono=True)),
    ("*", _P + r"/(renomear$|pessoas)", Regra(dono=True)),
    ("GET", _P + r"(/(problemas|estimadas|historico|versoes.*|renders))?$", Regra()),
    ("POST", _P + r"/(desfazer|refazer|rascunho/\w+|versoes/\{para\}/restaurar)$", Regra()),
    ("GET", _P + r"/.*cena$|" + _P + r"/cena$", Regra("visor3d")),
    ("GET", _P + r"/exportar/", Regra("exportar")),
    ("GET", _P + r"/pavimentos/\{pavimento\}/geometria$", Regra()),
    ("GET", _P + r"/pavimentos/\{pavimento\}/tinta", Regra("tinta")),
    ("GET", _P + r"/pavimentos/\{pavimento\}/acabamentos$", Regra("pisos")),
    ("*", _P + r"/pavimentos/\{pavimento\}/estrutura", Regra("estruturas")),
    ("GET", _P + r"/comodos/\{comodo\}/(vistas|elevacoes|variacoes|referencias)$", Regra()),
    ("PUT DELETE", _P + r"/comodos/\{comodo\}/variacoes/", Regra("cores")),
    ("GET", _P + r"/referencias/\{id_\}/arquivo$", Regra()),
    ("POST", _P + r"/referencias/\{id_\}/analisar$", Regra("ia")),
    ("POST DELETE", _P + r"/(comodos/\{comodo\}/)?referencias", Regra("referencias")),
    ("POST DELETE", _P + r"/(comodos|pavimentos)/\{\w+\}/renders$", Regra("fotos")),
    ("*", _P + r"/comodos/\{comodo\}/moveis/\{id_\}/(construcao|bancada|planejado)",
     Regra("planejados")),
    ("POST PATCH DELETE", _P + r"/comodos/\{comodo\}/moveis", Regra("moveis")),
    ("PATCH", _P + r"/imovel$", Regra()),
    ("POST PATCH DELETE", _P + r"/pavimentos", Regra("planta")),
]  # fmt: skip
_COMPILADAS = [(m.split(), re.compile(c), r) for m, c, r in _REGRAS]


def regra_da_rota(metodo: str, caminho: str) -> Regra | None:
    """``caminho`` com os nomes dos parâmetros, como na rota (``/projetos/{codigo}``)."""
    for metodos, padrao, regra in _COMPILADAS:
        if ("*" in metodos or metodo in metodos) and padrao.search(caminho):
            return regra
    return None


def banco(request: Request) -> Iterator[Session]:
    """Uma transação por pedido: commit se deu certo, rollback se deu erro."""
    with abrir_sessao(request.app.state.engine) as s:
        yield s


# "function": o commit acontece antes de a resposta sair, então o pedido seguinte já o vê
Banco = Annotated[Session, Depends(banco, scope="function")]


def conferir_origem(request: Request) -> None:
    """Pedido que grava, vindo da página de outro site, é recusado (o cookie iria junto)."""
    origem = request.headers.get("origin")
    if request.method in _LEITURA or origem is None:
        return
    config: Config = request.app.state.config
    if origem not in config.cors and urlsplit(origem).netloc != request.headers.get("host"):
        raise SemPermissaoError(403, "origem", "pedido vindo de um endereço não autorizado")


@dataclass
class Quem:
    """A pessoa logada, com o que o plano dela libera."""

    sessao: Session
    usuario: t.Usuario
    funcoes: set[str]

    def exigir(self, funcao: str) -> None:
        if funcao not in self.funcoes:
            raise SemPermissaoError(
                403, "modulo", f"'{FUNCOES[funcao].nome}' não está liberado na sua conta"
            )

    def acesso(self, codigo: str) -> Acesso:
        """Projeto de outra pessoa responde igual a projeto que não existe."""
        acesso = contas.acesso(self.sessao, self.usuario, codigo)
        if acesso is None:
            raise ProjetoInexistenteError(f"projeto '{codigo}' não está no banco")
        return acesso


def logado(request: Request, s: Banco) -> Quem:
    conferir_origem(request)
    codigo = request.cookies.get(COOKIE)
    u = contas.da_sessao(s, codigo) if codigo else None
    if u is None:
        raise SemPermissaoError(401, "entrar", "entre com a sua conta")
    return Quem(s, u, contas.funcoes(s, u))


QuemLogado = Annotated[Quem, Depends(logado)]


def _projeto_do_pedido(request: Request, s: Session) -> str | None:
    if "codigo" in request.path_params:
        return str(request.path_params["codigo"])
    if request.url.path.startswith("/renders/") and "id_" in request.path_params:
        try:
            id_ = int(request.path_params["id_"])
        except ValueError:
            return None  # o FastAPI recusa depois (422)
        dono = s.scalar(select(t.Projeto.codigo).join(t.Render).where(t.Render.id == id_))
        if dono is None:
            raise KeyError(f"render {id_} não existe")
        return dono
    return None


def autorizar(request: Request, quem: QuemLogado) -> None:
    """Deixa o pedido seguir ou levanta :class:`SemPermissaoError`."""
    rota: str = request.scope["route"].path
    regra = regra_da_rota(request.method, rota)
    if regra is None:
        raise SemPermissaoError(403, "sem_regra", "esta rota ainda não tem permissão definida")
    u = quem.usuario
    if regra.propria:
        return
    if u.trocar_senha:
        raise SemPermissaoError(403, "trocar_senha", "troque a senha provisória para continuar")
    if regra.admin and u.nivel != "admin":
        raise SemPermissaoError(403, "nivel", "só o admin pode fazer isso")
    nivel, escreve = cast(Nivel, u.nivel), request.method not in _LEITURA
    codigo = _projeto_do_pedido(request, quem.sessao)
    acesso: Acesso = quem.acesso(codigo) if codigo is not None else "dono"
    if regra.dono and acesso != "dono":
        raise SemPermissaoError(403, "nivel", "só o dono do projeto pode fazer isso")
    if escreve and not pode_editar(nivel, acesso):
        raise SemPermissaoError(403, "nivel", "você pode ver, mas não mudar")
    if regra.funcao is not None:
        quem.exigir(regra.funcao)
