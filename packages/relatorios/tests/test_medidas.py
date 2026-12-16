"""Planilha com todas as medidas: uma aba por cômodo, nada de fora, origem à vista."""

from datetime import date
from pathlib import Path

import pytest
from openpyxl import Workbook

from interiores_core.carregar import carregar
from interiores_core.medidas import medidas_em
from interiores_relatorios.medidas import AVISO_OBRA, _titulo_aba, linhas, montar_medidas

RAIZ = Path(__file__).resolve().parents[3]
DADOS = RAIZ / "packages" / "core" / "tests" / "dados" / "casa"
VARANDA = RAIZ / "projetos" / "casa-varanda"
DIA = date(2026, 12, 16)


def _textos(wb: Workbook, aba: str) -> list[list[object]]:
    return [[v for v in r if v is not None] for r in wb[aba].iter_rows(values_only=True)]


def test_todas_as_medidas_entram_uma_vez() -> None:
    c = carregar(VARANDA)
    esperadas = len(list(medidas_em(c.projeto))) + sum(
        len(list(medidas_em(d))) for d in c.dados_comodos.values()
    )
    assert len(list(linhas(c))) == esperadas
    wb = montar_medidas(c, data=DIA)
    assert wb["Todas as medidas"].max_row == esperadas + 1
    assert wb["Falta medir"].max_row == len(c.estimadas()) + 1


def test_uma_aba_por_comodo_com_aviso() -> None:
    c = carregar(VARANDA)
    wb = montar_medidas(c, data=DIA)
    nomes = [x.nome for p in c.projeto.pavimentos for x in p.comodos]
    assert wb.sheetnames[0] == "Resumo"
    assert len(wb.sheetnames) == len(nomes) + 3
    sala = next(x.nome for p in c.projeto.pavimentos for x in p.comodos if x.id == "sala")
    textos = _textos(wb, sala[:31])  # o Excel corta em 31 letras
    assert str(textos[1][0]).startswith(AVISO_OBRA)
    secoes = {str(r[0]) for r in textos if len(r) == 1}
    assert {"Cômodo", "Paredes", "Portas e janelas", "Móveis"} <= secoes


def test_um_comodo_so_e_unidade() -> None:
    c = carregar(DADOS)
    mm = montar_medidas(c, "quarto", data=DIA)
    m = montar_medidas(c, "quarto", "m", data=DIA)
    assert len(mm.sheetnames) == 4
    a = [r[5] for r in mm["Todas as medidas"].iter_rows(min_row=2, values_only=True)]
    b = [r[5] for r in m["Todas as medidas"].iter_rows(min_row=2, values_only=True)]
    assert [x / 1000 for x in a] == b
    with pytest.raises(KeyError):
        montar_medidas(c, "nao-existe")


def test_nome_de_aba_valido_e_unico() -> None:
    wb = Workbook()
    for _ in range(3):
        titulo = _titulo_aba(wb, "Sala: jantar/estar com um nome bem comprido", "Andar [1]")
        assert len(titulo) <= 31 and not set(titulo) & set("[]:*?/\\")
        wb.create_sheet(titulo)
    assert len(set(wb.sheetnames)) == 4


def test_nome_com_igual_nao_vira_formula() -> None:
    c = carregar(DADOS)
    c.dados_comodos["quarto"].moveis[0].nome = "=1+1"
    ws = montar_medidas(c, data=DIA)["Todas as medidas"]
    assert {x.data_type for x in ws["D"] if x.value == "=1+1"} == {"s"}


def test_aba_de_pisos_so_quando_ha_acabamento(tmp_path: Path) -> None:
    import json
    import shutil

    pasta = tmp_path / "casa"
    shutil.copytree(DADOS, pasta)
    assert "Pisos e forros" not in montar_medidas(carregar(pasta)).sheetnames
    arq = pasta / "projeto.json"
    d = json.loads(arq.read_text(encoding="utf-8"))
    peca = {"valor": 600, "origem": "projeto"}
    d["pavimentos"][0]["comodos"][0]["revestimento_piso"] = {
        "tipo": "porcelanato", "comprimento": peca, "largura": peca,
    }  # fmt: skip
    arq.write_text(json.dumps(d), encoding="utf-8")
    ws = montar_medidas(carregar(pasta))["Pisos e forros"]
    textos = [str(c.value) for linha in ws.iter_rows() for c in linha if c.value is not None]
    assert "Porcelanato 60 × 60 cm, acetinado" in textos
    assert any("estimado" in t for t in textos)
