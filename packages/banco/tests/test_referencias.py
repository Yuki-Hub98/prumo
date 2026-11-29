"""Fotos de referência no banco e na pasta ``referencias/<cômodo>/``."""

from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.orm import Session

from interiores_banco import arquivos
from interiores_banco import referencias as ref

PALETA = [{"cor": "#E8E2D8", "fracao": 0.6}]


def _ler(dados: bytes) -> tuple[str, list[dict[str, Any]]]:
    if not dados.startswith(b"FOTO"):
        raise ValueError("não é foto")
    return "image/png", PALETA


def test_guardar_listar_analisar_apagar(sessao: Session, casa: Path) -> None:
    arquivos.importar(sessao, casa)
    r, nova = ref.guardar(
        sessao, "casa", "quarto", "Quarto Pinterest!.PNG", b"FOTO1", "image/png", PALETA
    )
    assert nova and r.nome == "quarto-pinterest.png" and r.tamanho == 5
    # a mesma foto de novo: não duplica
    assert ref.guardar(sessao, "casa", "quarto", "outro.png", b"FOTO1", "image/png", PALETA) == (
        r,
        False,
    )
    # outra foto com o mesmo nome: ganha -2
    r2, _ = ref.guardar(sessao, "casa", "quarto", "quarto pinterest.png", b"FOTO2", "image/png", [])
    assert r2.nome == "quarto-pinterest-2.png"
    assert [x.nome for x in ref.listar(sessao, "casa", "quarto")] == [r.nome, r2.nome]
    assert ref.listar(sessao, "casa", "banheiro") == []
    ref.salvar_analise(sessao, r, {"estilo": "escandinavo"})
    assert ref.obter(sessao, "casa", r.id).analise == {"estilo": "escandinavo"}
    assert ref.obter(sessao, "casa", r.id).analisada_em is not None
    ref.apagar(sessao, r2)
    with pytest.raises(KeyError):
        ref.obter(sessao, "casa", r2.id)
    with pytest.raises(ref.ProjetoInexistenteError):
        ref.listar(sessao, "nao-tem", "quarto")
    with pytest.raises(ValueError):
        ref.guardar(
            sessao, "casa", "quarto", "grande.png", b"x" * (ref.LIMITE + 1), "image/png", []
        )


def test_pasta_do_projeto(sessao: Session, casa: Path) -> None:
    arquivos.importar(sessao, casa)
    pasta = casa / "referencias" / "quarto"
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "Minha Foto.png").write_bytes(b"FOTO-pasta")
    (pasta / "leia-me.txt").write_text("não é foto")
    (pasta / "quebrada.png").write_bytes(b"lixo")
    novas = ref.importar_pasta(sessao, "casa", casa, _ler)
    nomes = [r.nome for r in novas]
    assert "minha-foto.png" in nomes and "quebrada.png" not in nomes
    assert (pasta / "minha-foto.png").read_bytes() == b"FOTO-pasta"  # renomeada, sem cópia
    assert not (pasta / "Minha Foto.png").exists()
    assert ref.importar_pasta(sessao, "casa", casa, _ler) == []  # de novo: nada novo
    r, _ = ref.guardar(sessao, "casa", "banheiro", "box.webp", b"FOTO-box", "image/webp", [])
    ref.gravar_arquivo(casa, r)
    assert (casa / "referencias" / "banheiro" / "box.webp").read_bytes() == b"FOTO-box"
    ref.apagar_arquivo(casa, r)
    assert not (casa / "referencias" / "banheiro" / "box.webp").exists()
