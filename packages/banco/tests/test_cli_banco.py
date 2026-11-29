"""Comandos `interiores banco atualizar`, `importar` e `exportar`."""

from pathlib import Path

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session
from typer.testing import CliRunner

from interiores_banco import repositorio
from interiores_cli.main import app


@pytest.fixture
def cli(engine: Engine, sessao: Session, monkeypatch: pytest.MonkeyPatch) -> CliRunner:
    monkeypatch.setenv("INTERIORES_BANCO_URL", engine.url.render_as_string(hide_password=False))
    return CliRunner()


def test_importar_exportar_pela_cli(cli: CliRunner, casa: Path, sessao: Session) -> None:
    pastas = ["--projetos", str(casa.parent)]
    r = cli.invoke(app, ["banco", "atualizar"])
    assert r.exit_code == 0, r.output
    r = cli.invoke(app, ["importar", "casa", *pastas])
    assert r.exit_code == 0 and "versão 1" in r.output, r.output
    r = cli.invoke(app, ["importar", "casa", *pastas])
    assert "nada mudou" in r.output
    assert repositorio.ler(sessao, "casa")[1] == 1

    r = cli.invoke(app, ["exportar", "casa", *pastas])
    assert r.exit_code == 0 and "versão 1" in r.output, r.output
    r = cli.invoke(app, ["exportar", "nao-existe", *pastas])
    assert r.exit_code == 2 and "não está no banco" in r.output


def test_sem_banco_configurado(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for v in ("INTERIORES_BANCO_URL", "POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.chdir(tmp_path)  # sem .env
    r = CliRunner().invoke(app, ["banco", "atualizar"])
    assert r.exit_code == 2 and "banco não configurado" in r.output


def test_referencia_listar_baixar_e_gravar_analise(
    cli: CliRunner, casa: Path, sessao: Session, tmp_path: Path
) -> None:
    import json

    from interiores_banco import arquivos, referencias

    arquivos.importar(sessao, casa)
    r, _ = referencias.guardar(sessao, "casa", "quarto", "pinterest.jpg", b"JPEG", "image/jpeg", [])
    sessao.commit()

    saida = cli.invoke(app, ["referencia", "listar", "casa"])
    assert saida.exit_code == 0 and f"{r.id}  quarto/pinterest.jpg" in saida.output, saida.output
    assert "sem análise" in saida.output

    saida = cli.invoke(
        app, ["referencia", "baixar", "casa", "quarto/pinterest.jpg", "--saida", str(tmp_path)]
    )
    assert saida.exit_code == 0, saida.output
    assert (tmp_path / "casa" / "quarto" / "pinterest.jpg").read_bytes() == b"JPEG"

    analise = tmp_path / "analise.json"
    analise.write_text(json.dumps({
        "estilo": "escandinavo", "descricao": "quarto claro",
        "cores": {"parede": "#EEEAE4"}, "materiais": ["madeira clara"],
        "moveis": [{"tipo": "guarda_roupa", "descricao": "guarda-roupa com perfil",
                    "puxador": "perfil"}],
    }))  # fmt: skip
    saida = cli.invoke(app, ["referencia", "analise", "casa", str(r.id), str(analise)])
    assert saida.exit_code == 0 and "análise gravada" in saida.output, saida.output
    assert "Guarda-roupa: puxador → Perfil de alumínio" in saida.output
    sessao.expire_all()
    assert referencias.obter(sessao, "casa", r.id).analise["estilo"] == "escandinavo"  # type: ignore[index]
    assert "analisada: escandinavo" in cli.invoke(app, ["referencia", "listar", "casa"]).output

    analise.write_text(json.dumps({"estilo": "x"}))  # faltam campos
    saida = cli.invoke(app, ["referencia", "analise", "casa", str(r.id), str(analise)])
    assert saida.exit_code == 2 and "formato esperado" in saida.output
    saida = cli.invoke(app, ["referencia", "baixar", "casa", "quarto/nao-tem.jpg"])
    assert saida.exit_code == 2 and "não existe" in saida.output
