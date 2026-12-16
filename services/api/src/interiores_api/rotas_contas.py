"""Rotas de login, da própria conta, do gerenciamento (admin) e dos convidados do projeto."""

from __future__ import annotations

from typing import Annotated, cast

from fastapi import APIRouter, Query, Request, Response

from interiores_api import esquemas as e
from interiores_api.permissoes import (
    COOKIE,
    Banco,
    QuemLogado,
    SemPermissaoError,
    conferir_origem,
)
from interiores_banco import contas
from interiores_banco import tabelas as t
from interiores_core import contas as regras
from interiores_core.contas import Nivel

entrada = APIRouter(prefix="/sessao", tags=["conta"])
"""Antes do login: sem o porteiro."""
minha_conta = APIRouter(prefix="/sessao", tags=["conta"])
gerenciar = APIRouter(prefix="/contas", tags=["contas (admin)"])
pessoas = APIRouter(prefix="/projetos/{codigo}/pessoas", tags=["projetos"])


def _por_cookie(request: Request, resposta: Response, codigo: str) -> None:
    resposta.set_cookie(
        COOKIE,
        codigo,
        max_age=int(contas.VALIDADE.total_seconds()),
        httponly=True,  # o JavaScript da página não lê
        samesite="lax",
        secure=request.app.state.config.cookie_seguro,
    )


def _eu(s: Banco, u: t.Usuario) -> e.MinhaConta:
    return e.MinhaConta(
        login=u.login,
        nome=u.nome,
        nivel=cast(Nivel, u.nivel),
        plano=next(p.nome for p in contas.planos(s) if p.codigo == u.plano),
        funcoes=sorted(contas.funcoes(s, u)),
        trocar_senha=u.trocar_senha,
    )


@entrada.get("")
def ver_sessao(request: Request, s: Banco) -> e.EstadoSessao:
    """Quem está logado neste navegador (``conta`` vazia: ninguém)."""
    codigo = request.cookies.get(COOKIE)
    u = contas.da_sessao(s, codigo) if codigo else None
    return e.EstadoSessao(conta=_eu(s, u) if u else None, sem_contas=not contas.listar(s))


@entrada.post("", responses={401: {"model": e.ErroApi}})
def entrar(request: Request, resposta: Response, s: Banco, pedido: e.Entrar) -> e.MinhaConta:
    conferir_origem(request)
    achado = contas.entrar(s, pedido.login, pedido.senha)
    if achado is None:
        s.commit()  # a contagem de senhas erradas fica, mesmo respondendo erro
        raise SemPermissaoError(
            401,
            "senha",
            f"Login ou senha não conferem. Depois de {contas.FALHAS_ATE_ESPERAR} erros "
            "seguidos, espere 1 minuto.",
        )
    u, codigo = achado
    _por_cookie(request, resposta, codigo)
    return _eu(s, u)


@entrada.delete("", status_code=204)
def sair(request: Request, resposta: Response, s: Banco) -> None:
    conferir_origem(request)
    if codigo := request.cookies.get(COOKIE):
        contas.sair(s, codigo)
    resposta.delete_cookie(COOKIE)


@minha_conta.post("/senha")
def trocar_minha_senha(
    request: Request, resposta: Response, quem: QuemLogado, pedido: e.TrocarSenha
) -> e.MinhaConta:
    """Pede a senha atual. Sai de todos os outros aparelhos."""
    if not contas.senha_confere(pedido.atual, quem.usuario.senha):
        raise ValueError("a senha atual não confere")
    if pedido.nova == pedido.atual:
        raise ValueError("a senha nova precisa ser diferente da atual")
    contas.trocar_senha(quem.sessao, quem.usuario, pedido.nova)
    _por_cookie(request, resposta, contas.abrir_sessao(quem.sessao, quem.usuario))
    return _eu(quem.sessao, quem.usuario)


# ---------------------------------------------------------------- gerenciamento (admin)


def _conta(u: t.Usuario, projetos: int) -> e.Conta:
    return e.Conta(
        login=u.login,
        nome=u.nome,
        nivel=cast(Nivel, u.nivel),
        plano=u.plano,
        liberados=u.liberados,
        bloqueados=u.bloqueados,
        ativo=u.ativo,
        trocar_senha=u.trocar_senha,
        projetos=projetos,
        ultimo_acesso=u.ultimo_acesso.isoformat() if u.ultimo_acesso else None,
        criado_em=u.criado_em.isoformat(),
    )


@gerenciar.get("")
def listar_contas(s: Banco) -> list[e.Conta]:
    quantos = contas.projetos_por_dono(s)
    return [_conta(u, quantos.get(u.id, 0)) for u in contas.listar(s)]


@gerenciar.post("", status_code=201)
def criar_conta(s: Banco, pedido: e.NovaConta) -> e.SenhaProvisoria:
    """Cria a conta com uma senha provisória, mostrada só nesta resposta."""
    senha = contas.senha_provisoria()
    u = contas.criar(s, pedido.login, pedido.nome, pedido.nivel, pedido.plano, senha)
    return e.SenhaProvisoria(login=u.login, senha=senha)


@gerenciar.patch("/{login}")
def alterar_conta(s: Banco, quem: QuemLogado, login: str, pedido: e.AlterarConta) -> e.Conta:
    """Nome, nível, plano, módulos só desta conta e ativa/desativada. Só muda o que vier."""
    u = contas.obter(s, login)
    campos = pedido.model_dump(exclude_unset=True, exclude_none=True)
    perde_admin = campos.get("nivel", u.nivel) != "admin" or not campos.get("ativo", u.ativo)
    if u.nivel == "admin" and perde_admin:
        if u.id == quem.usuario.id:
            raise ValueError("você não pode tirar o próprio acesso de admin")
        contas.conferir_que_sobra_admin(s, u)
    codigos = [m.codigo for m in contas.modulos(s)]
    for lista in ("liberados", "bloqueados"):
        if lista in campos:
            campos[lista] = regras.conferir_itens(campos[lista], codigos, "módulo")
    if "plano" in campos:
        contas.obter_plano(s, campos["plano"])
    if "nome" in campos:
        campos["nome"] = campos["nome"].strip() or u.login
    for campo, valor in campos.items():
        setattr(u, campo, valor)
    if not u.ativo:
        contas.derrubar_sessoes(s, u)
    s.flush()
    return _conta(u, contas.projetos_por_dono(s).get(u.id, 0))


@gerenciar.post("/{login}/senha")
def nova_senha_provisoria(s: Banco, quem: QuemLogado, login: str) -> e.SenhaProvisoria:
    """Para quem esqueceu a senha. Sai de todos os aparelhos da pessoa."""
    u = contas.obter(s, login)
    if u.id == quem.usuario.id:
        raise ValueError("para a sua própria conta, use Trocar senha")
    senha = contas.senha_provisoria()
    contas.trocar_senha(s, u, senha, provisoria=True)
    return e.SenhaProvisoria(login=u.login, senha=senha)


@gerenciar.delete("/{login}", status_code=204)
def apagar_conta(
    s: Banco,
    quem: QuemLogado,
    login: str,
    confirmar: Annotated[str, Query(description="Repita o login para confirmar.")],
) -> None:
    """Só conta sem projetos; com projetos, desative."""
    u = contas.obter(s, login)
    if confirmar != u.login:
        raise ValueError(f"para apagar, confirme repetindo o login: {u.login}")
    if u.id == quem.usuario.id:
        raise ValueError("você não pode apagar a própria conta")
    contas.apagar(s, u)


@gerenciar.get("/planos")
def ver_planos(s: Banco) -> e.PlanosEModulos:
    """Funções do sistema, módulos e planos, como estão agora."""
    return e.PlanosEModulos(
        funcoes=[
            e.FuncaoResumo(codigo=c, nome=f.nome, descricao=f.descricao)
            for c, f in regras.FUNCOES.items()
        ],
        modulos=[
            e.PacoteResumo(codigo=m.codigo, nome=m.nome, descricao=m.descricao, itens=m.funcoes)
            for m in contas.modulos(s)
        ],
        planos=[
            e.PacoteResumo(codigo=p.codigo, nome=p.nome, descricao=p.descricao, itens=p.modulos)
            for p in contas.planos(s)
        ],
    )


Codigo = Annotated[str, e.PADRAO_CODIGO]


@gerenciar.put("/modulos/{codigo_modulo}")
def salvar_modulo(s: Banco, codigo_modulo: Codigo, pedido: e.SalvarPacote) -> e.PlanosEModulos:
    """Cria ou muda um módulo: nome e as funções que ele libera. Vale na hora."""
    funcoes = regras.conferir_itens(pedido.itens, regras.FUNCOES, "função")
    contas.salvar_modulo(s, codigo_modulo, pedido.nome.strip(), pedido.descricao.strip(), funcoes)
    return ver_planos(s)


@gerenciar.delete("/modulos/{codigo_modulo}")
def apagar_modulo(s: Banco, codigo_modulo: str) -> e.PlanosEModulos:
    """Sai também dos planos e das contas que o usavam."""
    contas.apagar_modulo(s, codigo_modulo)
    return ver_planos(s)


@gerenciar.put("/planos/{codigo_plano}")
def salvar_plano(s: Banco, codigo_plano: Codigo, pedido: e.SalvarPacote) -> e.PlanosEModulos:
    """Cria ou muda um plano: nome e os módulos dele. Vale na hora para quem o tem."""
    modulos = regras.conferir_itens(pedido.itens, [m.codigo for m in contas.modulos(s)], "módulo")
    contas.salvar_plano(s, codigo_plano, pedido.nome.strip(), pedido.descricao.strip(), modulos)
    return ver_planos(s)


@gerenciar.delete("/planos/{codigo_plano}")
def apagar_plano(s: Banco, codigo_plano: str) -> e.PlanosEModulos:
    """Só plano que nenhuma conta usa."""
    contas.apagar_plano(s, codigo_plano)
    return ver_planos(s)


# ---------------------------------------------------------------- convidados do projeto


@pessoas.get("")
def listar_pessoas(s: Banco, codigo: str) -> list[e.Pessoa]:
    return [
        e.Pessoa(login=u.login, nome=u.nome, pode_editar=pode)
        for u, pode in contas.pessoas(s, codigo)
    ]


@pessoas.put("/{login}")
def convidar(s: Banco, codigo: str, login: str, pedido: e.Convite) -> list[e.Pessoa]:
    """Deixa outra conta ver (ou editar) este projeto."""
    contas.convidar(s, codigo, login, pedido.pode_editar)
    return listar_pessoas(s, codigo)


@pessoas.delete("/{login}")
def desconvidar(s: Banco, codigo: str, login: str) -> list[e.Pessoa]:
    contas.desconvidar(s, codigo, login)
    return listar_pessoas(s, codigo)
