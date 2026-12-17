"""Fotos de referência dos cômodos no banco, e a cópia delas em ``referencias/<cômodo>/``.

A paleta (e a análise da IA) chega pronta de quem chama: este pacote não abre imagem.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from interiores_banco import tabelas as t

EXTENSAO = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
TIPO = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
LIMITE = 15 * 1024 * 1024
"""Maior foto aceita (bytes)."""
FOTOS_POR_PROJETO = 200
"""Para uma conta não encher o disco."""


class ProjetoInexistenteError(KeyError):
    pass


def _projeto(sessao: Session, codigo: str) -> t.Projeto:
    p = sessao.scalars(select(t.Projeto).where(t.Projeto.codigo == codigo)).first()
    if p is None:
        raise ProjetoInexistenteError(f"projeto '{codigo}' não está no banco")
    return p


def _nome(base: str, tipo: str) -> str:
    """Nome de arquivo limpo (minúsculas, sem acento) com a extensão do tipo."""
    s = unicodedata.normalize("NFKD", Path(base).stem).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-") or "foto"
    return s[:80] + EXTENSAO[tipo]


def listar(sessao: Session, codigo: str, comodo: str | None = None) -> list[t.Referencia]:
    """Fotos do cômodo (sem ``comodo``: do projeto todo, por cômodo), na ordem em que entraram."""
    p = _projeto(sessao, codigo)
    q = select(t.Referencia).where(t.Referencia.projeto_id == p.id)
    if comodo is not None:
        q = q.where(t.Referencia.comodo == comodo)
    return list(
        sessao.scalars(q.order_by(t.Referencia.comodo, t.Referencia.criado_em, t.Referencia.id))
    )


def obter(sessao: Session, codigo: str, id_: int) -> t.Referencia:
    p = _projeto(sessao, codigo)
    r = sessao.get(t.Referencia, id_)
    if r is None or r.projeto_id != p.id:
        raise KeyError(f"foto de referência {id_} não existe")
    return r


def conferir_tamanho(dados: bytes) -> None:
    if len(dados) > LIMITE:
        raise ValueError(f"foto maior que {LIMITE // (1024 * 1024)} MB")


def guardar(
    sessao: Session,
    codigo: str,
    comodo: str,
    nome: str,
    dados: bytes,
    tipo: str,
    paleta: list[dict[str, Any]],
) -> tuple[t.Referencia, bool]:
    """Guarda a foto; a mesma foto (mesmo conteúdo) no mesmo cômodo não entra de novo.
    Devolve ``(foto, nova)``."""
    conferir_tamanho(dados)
    p = _projeto(sessao, codigo)
    sha = hashlib.sha256(dados).hexdigest()
    mesma = sessao.scalars(
        select(t.Referencia).where(
            t.Referencia.projeto_id == p.id,
            t.Referencia.comodo == comodo,
            t.Referencia.sha256 == sha,
        )
    ).first()
    if mesma is not None:
        return mesma, False
    quantas = sessao.scalar(select(func.count(t.Referencia.id)).filter_by(projeto_id=p.id)) or 0
    if quantas >= FOTOS_POR_PROJETO:
        raise ValueError(f"o projeto já tem {FOTOS_POR_PROJETO} fotos: apague alguma antes")
    usados = {r.nome for r in listar(sessao, codigo, comodo)}
    final, n = _nome(nome, tipo), 2
    while final in usados:
        base = _nome(nome, tipo)
        final, n = f"{Path(base).stem}-{n}{Path(base).suffix}", n + 1
    r = t.Referencia(
        projeto_id=p.id, comodo=comodo, nome=final, tipo=tipo, tamanho=len(dados),
        sha256=sha, dados=dados, paleta=paleta,
    )  # fmt: skip
    sessao.add(r)
    sessao.flush()
    return r, True


def salvar_analise(sessao: Session, r: t.Referencia, analise: dict[str, Any]) -> None:
    r.analise = analise
    r.analisada_em = datetime.now(UTC)
    sessao.flush()


def apagar(sessao: Session, r: t.Referencia) -> None:
    sessao.delete(r)
    sessao.flush()


# ------------------------------------------------------------------ pasta do projeto


def caminho(pasta: Path, r: t.Referencia) -> Path:
    return pasta / "referencias" / r.comodo / r.nome


def gravar_arquivo(pasta: Path, r: t.Referencia) -> None:
    """Copia a foto para ``referencias/<cômodo>/`` (a pasta versionada do projeto)."""
    destino = caminho(pasta, r)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(r.dados)


def apagar_arquivo(pasta: Path, r: t.Referencia) -> None:
    caminho(pasta, r).unlink(missing_ok=True)


def importar_pasta(
    sessao: Session,
    codigo: str,
    pasta: Path,
    ler_foto: Callable[[bytes], tuple[str, list[dict[str, Any]]]],
) -> list[t.Referencia]:
    """Traz para o banco as fotos postas direto em ``referencias/<cômodo>/`` (CLI, Claude).
    ``ler_foto`` dá o tipo e a paleta (erro = não é foto: fica de fora). Não apaga nada."""
    novas: list[t.Referencia] = []
    for arq in sorted((pasta / "referencias").glob("*/*")):
        if arq.suffix.lower() not in TIPO:
            continue
        dados = arq.read_bytes()
        try:
            tipo, paleta = ler_foto(dados)
        except ValueError:
            continue
        r, nova = guardar(sessao, codigo, arq.parent.name, arq.name, dados, tipo, paleta)
        if nova:
            novas.append(r)
            if r.nome != arq.name:  # o nome foi limpo: a pasta fica com o nome do banco
                arq.rename(caminho(pasta, r))
    return novas
