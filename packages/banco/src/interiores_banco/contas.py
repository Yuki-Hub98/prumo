"""Contas no banco: senha, sessão de login, dono e convidados dos projetos, módulos e planos.

Nada aqui faz commit. As regras (níveis, funções, o que cada plano dá) são do
:mod:`interiores_core.contas`.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import cast

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from interiores_banco import tabelas as t
from interiores_core import contas as regras
from interiores_core.contas import Acesso, Nivel

_N, _R, _P = 2**15, 8, 1  # ~50 ms e 32 MB por conferência
_MEMORIA = 64 * 1024 * 1024
VALIDADE = timedelta(days=30)
"""Sem usar por este tempo, a pessoa entra de novo."""
_RENOVAR = timedelta(minutes=5)
FALHAS_ATE_ESPERAR = 5
_ESPERA = timedelta(minutes=1)

# ---------------------------------------------------------------- senha


def _scrypt(senha: str, sal: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(senha.encode(), salt=sal, n=n, r=r, p=p, maxmem=_MEMORIA, dklen=32)


def resumir_senha(senha: str) -> str:
    sal = secrets.token_bytes(16)
    partes = [base64.b64encode(x).decode() for x in (sal, _scrypt(senha, sal, _N, _R, _P))]
    return f"scrypt${_N}${_R}${_P}${partes[0]}${partes[1]}"


def senha_confere(senha: str, guardada: str) -> bool:
    _, n, r, p, sal, resumo = guardada.split("$")
    feito = _scrypt(senha, base64.b64decode(sal), int(n), int(r), int(p))
    return hmac.compare_digest(feito, base64.b64decode(resumo))


@lru_cache(maxsize=1)
def _senha_de_ninguem() -> str:
    return resumir_senha(secrets.token_urlsafe())


def senha_provisoria() -> str:
    """Fácil de ditar: sem 0/o, 1/l/i. Ex.: ``kf7m-x2rp-9dth``."""
    letras = "abcdefghjkmnpqrstuvwxyz23456789"
    return "-".join("".join(secrets.choice(letras) for _ in range(4)) for _ in range(3))


# ---------------------------------------------------------------- sessão


def _resumo(codigo: str) -> str:
    return hashlib.sha256(codigo.encode()).hexdigest()


def entrar(sessao: Session, login: str, senha: str) -> tuple[t.Usuario, str] | None:
    """A conta e o código da sessão nova, ou ``None`` (login, senha ou conta inativa: não se
    diz qual). Depois de algumas senhas erradas, a conta espera um pouco."""
    agora = datetime.now(UTC)
    u = sessao.scalar(
        select(t.Usuario).where(t.Usuario.login == login.strip().lower()).with_for_update()
    )
    # sem conta, confere assim mesmo: o tempo da resposta não conta quais logins existem
    certa = senha_confere(senha[: regras.SENHA_MAXIMA + 1], u.senha if u else _senha_de_ninguem())
    if u is None or not u.ativo or (u.bloqueado_ate and u.bloqueado_ate > agora):
        return None
    if not certa:
        u.falhas += 1
        if u.falhas >= FALHAS_ATE_ESPERAR:
            u.falhas, u.bloqueado_ate = 0, agora + _ESPERA
        sessao.flush()
        return None
    u.falhas, u.bloqueado_ate, u.ultimo_acesso = 0, None, agora
    sessao.execute(delete(t.SessaoLogin).where(t.SessaoLogin.expira_em < agora))
    return u, abrir_sessao(sessao, u)


def abrir_sessao(sessao: Session, u: t.Usuario) -> str:
    codigo, agora = secrets.token_urlsafe(32), datetime.now(UTC)
    sessao.add(
        t.SessaoLogin(
            resumo=_resumo(codigo), usuario_id=u.id, expira_em=agora + VALIDADE, visto_em=agora
        )
    )
    sessao.flush()
    return codigo


def da_sessao(sessao: Session, codigo: str) -> t.Usuario | None:
    """De quem é a sessão (``None``: não existe, venceu ou a conta foi desativada)."""
    agora = datetime.now(UTC)
    achado = sessao.execute(
        select(t.SessaoLogin, t.Usuario)
        .join(t.Usuario, t.Usuario.id == t.SessaoLogin.usuario_id)
        .where(t.SessaoLogin.resumo == _resumo(codigo), t.SessaoLogin.expira_em > agora)
    ).first()
    if achado is None or not achado[1].ativo:
        return None
    linha, u = achado
    if agora - linha.visto_em > _RENOVAR:
        linha.visto_em, linha.expira_em, u.ultimo_acesso = agora, agora + VALIDADE, agora
    return u


def sair(sessao: Session, codigo: str) -> None:
    sessao.execute(delete(t.SessaoLogin).where(t.SessaoLogin.resumo == _resumo(codigo)))


def derrubar_sessoes(sessao: Session, u: t.Usuario) -> None:
    sessao.execute(delete(t.SessaoLogin).where(t.SessaoLogin.usuario_id == u.id))


# ---------------------------------------------------------------- contas


def listar(sessao: Session) -> list[t.Usuario]:
    return list(sessao.scalars(select(t.Usuario).order_by(t.Usuario.login)))


def obter(sessao: Session, login: str) -> t.Usuario:
    u = sessao.scalar(select(t.Usuario).where(t.Usuario.login == login.strip().lower()))
    if u is None:
        raise KeyError(f"a conta '{login}' não existe")
    return u


def criar(
    sessao: Session,
    login: str,
    nome: str,
    nivel: Nivel,
    plano: str,
    senha: str,
    provisoria: bool = True,
) -> t.Usuario:
    login = regras.conferir_login(login)
    regras.conferir_senha(senha, login)
    if sessao.scalar(select(t.Usuario.id).where(t.Usuario.login == login)) is not None:
        raise ValueError(f"já existe uma conta '{login}'")
    obter_plano(sessao, plano)
    u = t.Usuario(
        login=login,
        nome=nome.strip() or login,
        nivel=nivel,
        plano=plano,
        liberados=[],
        bloqueados=[],
        senha=resumir_senha(senha),
        trocar_senha=provisoria,
        ativo=True,
        falhas=0,
    )
    sessao.add(u)
    sessao.flush()
    return u


def trocar_senha(sessao: Session, u: t.Usuario, senha: str, provisoria: bool = False) -> None:
    """Troca e derruba todas as sessões da conta."""
    regras.conferir_senha(senha, u.login)
    u.senha, u.trocar_senha, u.falhas, u.bloqueado_ate = resumir_senha(senha), provisoria, 0, None
    derrubar_sessoes(sessao, u)
    sessao.flush()


def conferir_que_sobra_admin(sessao: Session, u: t.Usuario) -> None:
    """Chame antes de tirar o admin de ``u``: sem nenhum, ninguém mais gerencia as contas."""
    # trava as linhas dos admins: dois pedidos juntos não tiram os dois últimos
    ids = sessao.scalars(
        select(t.Usuario.id)
        .where(t.Usuario.nivel == "admin", t.Usuario.ativo)
        .order_by(t.Usuario.id)
        .with_for_update()
    ).all()
    if not set(ids) - {u.id}:
        raise ValueError("precisa sobrar pelo menos um admin ativo")


def apagar(sessao: Session, u: t.Usuario) -> None:
    quantos = sessao.scalar(select(func.count(t.Projeto.id)).where(t.Projeto.dono_id == u.id))
    if quantos:
        raise ValueError(f"'{u.login}' tem {quantos} projeto(s): desative a conta em vez de apagar")
    sessao.delete(u)
    sessao.flush()


def criar_admin(sessao: Session, login: str, senha: str, nome: str = "") -> t.Usuario:
    """Cria o admin, ou devolve o acesso a uma conta que já existe (senha nova e nível admin).
    Ele fica com o que ainda não tem dono."""
    garantir_padroes(sessao)
    existente = sessao.scalar(
        select(t.Usuario).where(t.Usuario.login == regras.conferir_login(login))
    )
    if existente is None:
        u = criar(sessao, login, nome, "admin", regras.PLANO_COMPLETO, senha, provisoria=False)
    else:
        u = existente
        trocar_senha(sessao, u, senha)
        u.nivel, u.ativo = "admin", True
        sessao.flush()
    adotar_sem_dono(sessao)
    return u


def adotar_sem_dono(sessao: Session) -> str | None:
    """Dá ao primeiro admin os projetos, modelos e preferências sem dono (de antes do login ou
    importados dos arquivos). Devolve o login dele (``None``: ainda não há admin)."""
    u = sessao.scalar(
        select(t.Usuario).where(t.Usuario.nivel == "admin").order_by(t.Usuario.id).limit(1)
    )
    if u is None:
        return None
    for tabela in (t.Projeto, t.ModeloProprio, t.ModeloAbertura):
        sessao.execute(update(tabela).where(tabela.dono_id.is_(None)).values(dono_id=u.id))
    ja_tem = select(t.Preferencia.chave).where(t.Preferencia.usuario_id == u.id)
    sessao.execute(
        update(t.Preferencia)
        .where(t.Preferencia.usuario_id.is_(None), t.Preferencia.chave.not_in(ja_tem))
        .values(usuario_id=u.id)
        .execution_options(synchronize_session=False)
    )
    sessao.flush()
    return u.login


# ---------------------------------------------------------------- módulos e planos


def garantir_padroes(sessao: Session) -> None:
    """Os módulos e planos iniciais, só se ainda não houver nenhum."""
    if sessao.scalar(select(func.count()).select_from(t.Plano)):
        return
    for i, (codigo, m) in enumerate(regras.MODULOS_PADRAO.items()):
        sessao.add(
            t.Modulo(
                codigo=codigo, nome=m.nome, descricao=m.descricao, funcoes=list(m.itens), ordem=i
            )
        )
    for i, (codigo, p) in enumerate(regras.PLANOS_PADRAO.items()):
        sessao.add(
            t.Plano(
                codigo=codigo, nome=p.nome, descricao=p.descricao, modulos=list(p.itens), ordem=i
            )
        )
    sessao.flush()


def modulos(sessao: Session) -> list[t.Modulo]:
    return list(sessao.scalars(select(t.Modulo).order_by(t.Modulo.ordem, t.Modulo.codigo)))


def planos(sessao: Session) -> list[t.Plano]:
    return list(sessao.scalars(select(t.Plano).order_by(t.Plano.ordem, t.Plano.codigo)))


def obter_plano(sessao: Session, codigo: str) -> t.Plano:
    p = sessao.get(t.Plano, codigo)
    if p is None:
        raise ValueError(f"o plano '{codigo}' não existe")
    return p


def _proxima_ordem(sessao: Session, tabela: type[t.Modulo] | type[t.Plano]) -> int:
    return (sessao.scalar(select(func.max(tabela.ordem))) or 0) + 1


def salvar_modulo(
    sessao: Session, codigo: str, nome: str, descricao: str, funcoes_: list[str]
) -> None:
    m = sessao.get(t.Modulo, codigo)
    if m is None:
        m = t.Modulo(codigo=codigo, ordem=_proxima_ordem(sessao, t.Modulo))
        sessao.add(m)
    m.nome, m.descricao, m.funcoes = nome, descricao, funcoes_
    sessao.flush()


def salvar_plano(
    sessao: Session, codigo: str, nome: str, descricao: str, modulos_: list[str]
) -> None:
    p = sessao.get(t.Plano, codigo)
    if p is None:
        p = t.Plano(codigo=codigo, ordem=_proxima_ordem(sessao, t.Plano))
        sessao.add(p)
    p.nome, p.descricao, p.modulos = nome, descricao, modulos_
    sessao.flush()


def apagar_modulo(sessao: Session, codigo: str) -> None:
    """Tira também dos planos e das contas."""
    m = sessao.get(t.Modulo, codigo)
    if m is None:
        raise KeyError(f"o módulo '{codigo}' não existe")
    for p in planos(sessao):
        p.modulos = [x for x in p.modulos if x != codigo]
    for u in listar(sessao):
        u.liberados = [x for x in u.liberados if x != codigo]
        u.bloqueados = [x for x in u.bloqueados if x != codigo]
    sessao.delete(m)
    sessao.flush()


def apagar_plano(sessao: Session, codigo: str) -> None:
    p = obter_plano(sessao, codigo)
    quantos = sessao.scalar(select(func.count(t.Usuario.id)).where(t.Usuario.plano == codigo))
    if quantos:
        raise ValueError(f"{quantos} conta(s) usam o plano '{p.nome}': troque o plano delas antes")
    sessao.delete(p)
    sessao.flush()


def funcoes(sessao: Session, u: t.Usuario) -> set[str]:
    """Funções do sistema que a conta pode usar agora."""
    return regras.funcoes_liberadas(
        cast(Nivel, u.nivel),
        obter_plano(sessao, u.plano).modulos,
        u.liberados,
        u.bloqueados,
        {m.codigo: m.funcoes for m in modulos(sessao)},
    )


# ---------------------------------------------------------------- projetos


def acesso(sessao: Session, u: t.Usuario, codigo: str) -> Acesso | None:
    """O que ``u`` pode no projeto. ``None``: não é dele nem foi convidado (ou não existe).
    Ser admin não abre o projeto dos outros."""
    linha = sessao.execute(
        select(t.Projeto.dono_id, t.ProjetoPessoa.pode_editar)
        .outerjoin(
            t.ProjetoPessoa,
            (t.ProjetoPessoa.projeto_id == t.Projeto.id) & (t.ProjetoPessoa.usuario_id == u.id),
        )
        .where(t.Projeto.codigo == codigo)
    ).first()
    if linha is None:
        return None
    if linha.dono_id == u.id:
        return "dono"
    if linha.pode_editar is None:
        return None
    return "edicao" if linha.pode_editar else "leitura"


def pessoas(sessao: Session, codigo: str) -> list[tuple[t.Usuario, bool]]:
    """Convidados do projeto e se podem editar."""
    return [
        (u, pode)
        for u, pode in sessao.execute(
            select(t.Usuario, t.ProjetoPessoa.pode_editar)
            .join(t.ProjetoPessoa, t.ProjetoPessoa.usuario_id == t.Usuario.id)
            .join(t.Projeto, t.Projeto.id == t.ProjetoPessoa.projeto_id)
            .where(t.Projeto.codigo == codigo)
            .order_by(t.Usuario.login)
        )
    ]


def convidar(sessao: Session, codigo: str, login: str, editar: bool) -> None:
    projeto = sessao.scalars(select(t.Projeto).where(t.Projeto.codigo == codigo)).one()
    u = obter(sessao, login)
    if u.id == projeto.dono_id:
        raise ValueError("o projeto já é seu")
    sessao.merge(t.ProjetoPessoa(projeto_id=projeto.id, usuario_id=u.id, pode_editar=editar))
    sessao.flush()


def desconvidar(sessao: Session, codigo: str, login: str) -> None:
    sessao.execute(
        delete(t.ProjetoPessoa).where(
            t.ProjetoPessoa.usuario_id == obter(sessao, login).id,
            t.ProjetoPessoa.projeto_id
            == select(t.Projeto.id).where(t.Projeto.codigo == codigo).scalar_subquery(),
        )
    )


def projetos_por_dono(sessao: Session) -> dict[int, int]:
    return {
        dono: quantos
        for dono, quantos in sessao.execute(
            select(t.Projeto.dono_id, func.count(t.Projeto.id)).group_by(t.Projeto.dono_id)
        )
        if dono is not None
    }
