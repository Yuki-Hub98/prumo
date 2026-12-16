"""Exportar o projeto (a casa toda ou um cômodo) em arquivos para baixar.

Módulo à parte: junta o que ``cad`` e ``relatorios`` já sabem fazer, sempre com a versão
atual do banco (rascunho incluído). Nada é gravado em disco.

- ``medidas``: planilha com todas as medidas, uma aba por cômodo;
- ``pdf``: plantas, cortes, paredes e planejados com cotas, num PDF só;
- ``dxf``: os mesmos desenhos para CAD, num ``.zip``;
- ``json``: o projeto num arquivo só;
- ``tudo``: tudo isso, mais listas de corte e tinta, num ``.zip``.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from io import BytesIO, StringIO
from typing import Annotated, Any, Literal
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from fastapi import APIRouter, Query
from fastapi.responses import Response

from interiores_api.rotas import Svc
from interiores_cad.movel import desenhar_movel
from interiores_cad.pdf import pdf_de_folhas
from interiores_cad.planta import Desenho, desenhar_planta
from interiores_cad.vistas import desenhar_vistas
from interiores_core import geometria
from interiores_core.carregar import ProjetoCarregado
from interiores_core.planejado import ConstrucaoInvalidaError
from interiores_relatorios.lista_corte import montar_planilha as planilha_corte
from interiores_relatorios.medidas import Unidade, montar_medidas
from interiores_relatorios.tinta import montar_planilha as planilha_tinta

Formato = Literal["medidas", "pdf", "dxf", "json", "tudo"]

_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
_SAIDAS: dict[Formato, tuple[str, str]] = {
    "medidas": ("-medidas.xlsx", _XLSX),
    "pdf": ("-desenhos.pdf", "application/pdf"),
    "dxf": ("-desenhos-dxf.zip", "application/zip"),
    "json": (".json", "application/json"),
    "tudo": ("-tudo.zip", "application/zip"),
}

exportar = APIRouter(prefix="/projetos/{codigo}/exportar", tags=["exportar"])


@exportar.get("/{formato}", response_class=Response)
def baixar(
    svc: Svc,
    codigo: str,
    formato: Formato,
    comodo: Annotated[str | None, Query(description="Só este cômodo (sem = a casa toda).")] = None,
    unidade: Annotated[Unidade, Query(description="Unidade da planilha de medidas.")] = "mm",
) -> Response:
    """Baixa a casa toda ou um cômodo: ``medidas``, ``pdf``, ``dxf``, ``json`` ou ``tudo``."""
    carregado, versao = svc.carregado(codigo)
    if comodo is not None and carregado.projeto.pavimento_do_comodo(comodo) is None:
        raise KeyError(f"cômodo '{comodo}' não existe no projeto")
    dados = _gerar(carregado, versao, formato, comodo, unidade)
    final, tipo = _SAIDAS[formato]
    nome = f"{codigo}{f'-{comodo}' if comodo else ''}-v{versao}{final}"
    return Response(
        dados, media_type=tipo, headers={"Content-Disposition": f'attachment; filename="{nome}"'}
    )


def _gerar(
    carregado: ProjetoCarregado, versao: int, formato: Formato, comodo: str | None, unidade: Unidade
) -> bytes:
    if formato == "medidas":
        return _planilha(montar_medidas(carregado, comodo, unidade))
    if formato == "json":
        return _json(carregado, versao, comodo)
    folhas = list(desenhos(carregado, comodo))
    if formato == "pdf":
        return _pdf(carregado, folhas, comodo)
    arquivos = {f"desenhos-dxf/{nome}.dxf": _dxf(d) for nome, d in folhas}
    if formato == "tudo":
        arquivos["medidas.xlsx"] = _planilha(montar_medidas(carregado, comodo, unidade))
        arquivos["projeto.json"] = _json(carregado, versao, comodo)
        if folhas:
            arquivos["desenhos.pdf"] = _pdf(carregado, folhas, comodo)
        for c, m in _planejados(carregado, comodo):
            arquivos[f"listas-de-corte/{c}-{m}.xlsx"] = _planilha(planilha_corte(carregado, c, m))
        if comodo is None:  # a conta de tinta é do andar inteiro
            for p in carregado.projeto.pavimentos:
                arquivos[f"tinta-{p.id}.xlsx"] = _planilha(planilha_tinta(carregado, p.id, {}))
    return _zip(arquivos)


def desenhos(carregado: ProjetoCarregado, comodo: str | None) -> Iterator[tuple[str, Desenho]]:
    """Nome e folha de cada desenho: a planta de cada andar, depois os cômodos dele.

    Cômodo que ainda não fecha fica de fora na casa toda; pedido sozinho, é ``ValueError``.
    """
    for pav in carregado.projeto.pavimentos:
        if comodo is None and pav.paredes:
            yield f"{pav.id}/planta", desenhar_planta(carregado, pav.id)
        for c in pav.comodos:
            if comodo not in (None, c.id):
                continue
            if comodo is None and geometria.poligono_eixo(pav, c) is None:
                continue
            base = f"{pav.id}/{c.id}"
            yield f"{base}/planta", desenhar_planta(carregado, pav.id, c.id)
            for vista, desenho in desenhar_vistas(carregado, pav.id, c.id):
                yield f"{base}/{vista.nome}", desenho
            for _, m in _planejados(carregado, c.id):
                yield f"{base}/planejado-{m}", desenhar_movel(carregado, c.id, m)


def _planejados(carregado: ProjetoCarregado, comodo: str | None) -> Iterator[tuple[str, str]]:
    """Planejados e bancadas que dão para montar (os inválidos já aparecem em Problemas)."""
    from interiores_core import bancada, planejado

    for nome, dados in sorted(carregado.dados_comodos.items()):
        if comodo not in (None, nome):
            continue
        for m in dados.moveis:
            if m.construcao is None and m.bancada is None:
                continue
            try:
                _ = bancada.calcular(m) if m.bancada is not None else planejado.calcular(m)
            except ConstrucaoInvalidaError:
                continue
            yield nome, m.id


def _json(carregado: ProjetoCarregado, versao: int, comodo: str | None) -> bytes:
    """O projeto num arquivo só; no cômodo, o pavimento recortado nele."""
    projeto = carregado.projeto
    if comodo is not None:
        pav = projeto.pavimento_do_comodo(comodo)
        assert pav is not None
        recorte = geometria.recorte_do_comodo(pav, comodo)
        projeto = projeto.model_copy(update={"pavimentos": [recorte]})
    do_escopo = [c for c in (carregado.dados_comodos | carregado.variacoes) if comodo in (None, c)]
    dados: dict[str, Any] = {
        "versao": versao,
        "unidade": "mm",
        "projeto": projeto.model_dump(mode="json", exclude_none=True),
        "comodos": {
            c: carregado.dados_comodos[c].model_dump(mode="json", exclude_none=True)
            for c in sorted(do_escopo)
            if c in carregado.dados_comodos
        },
        "variacoes": {
            c: {
                nome: v.model_dump(mode="json", exclude_none=True)
                for nome, v in carregado.variacoes[c].items()
            }
            for c in sorted(do_escopo)
            if c in carregado.variacoes
        },
        "regras": carregado.regras,
    }
    return (json.dumps(dados, ensure_ascii=False, indent=2, default=str) + "\n").encode()


def _pdf(
    carregado: ProjetoCarregado, folhas: list[tuple[str, Desenho]], comodo: str | None
) -> bytes:
    if not folhas:
        raise ValueError("não há nada para desenhar: crie as paredes primeiro")
    return pdf_de_folhas((d for _, d in folhas), f"{carregado.projeto.projeto} {comodo or ''}")


def _dxf(desenho: Desenho) -> bytes:
    texto = StringIO()
    desenho.doc.write(texto)
    return texto.getvalue().encode("utf-8")


def _planilha(wb: Any) -> bytes:
    buffer = BytesIO()
    wb.save(buffer)  # ``Workbook`` do openpyxl (sem tipos)
    return buffer.getvalue()


def _zip(arquivos: dict[str, bytes]) -> bytes:
    if not arquivos:
        raise ValueError("não há nada para desenhar: crie as paredes primeiro")
    buffer = BytesIO()
    with ZipFile(buffer, "w") as z:
        for nome, dados in sorted(arquivos.items()):
            z.writestr(ZipInfo(nome), dados, ZIP_DEFLATED)
    return buffer.getvalue()
