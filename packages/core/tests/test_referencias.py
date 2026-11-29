"""Referência por foto: paleta e análise da IA virando variação e sugestões."""

from typing import Any

from interiores_core.modelo import Movel
from interiores_core.referencias import (
    AnaliseFoto,
    CorDaFoto,
    cores_da_paleta,
    opcoes_para_a_ia,
    sugestoes,
    variacao_da_foto,
)


def _m(v: int) -> dict[str, Any]:
    return {"valor": v, "origem": "projeto"}


def _movel(id_: str, tipo: str, **extra: Any) -> Movel:
    return Movel.model_validate({
        "id": id_, "tipo": tipo, "centro": [0, 0],
        "largura": _m(1000), "profundidade": _m(500), "altura": _m(800), **extra,
    })  # fmt: skip


def test_onde_vai_cada_cor_da_paleta() -> None:
    paleta = [
        CorDaFoto(cor="#E8E2D8", fracao=0.45),  # bege claro: parede (a clara que mais aparece)
        CorDaFoto(cor="#8B5A2B", fracao=0.20),  # madeira: piso
        CorDaFoto(cor="#FBFBFA", fracao=0.10),  # quase branco: teto (a mais clara)
        CorDaFoto(cor="#2E3440", fracao=0.15),  # grafite
        CorDaFoto(cor="#7A8B6F", fracao=0.10),  # verde
    ]
    c = cores_da_paleta(paleta)
    assert (c.parede, c.piso, c.teto) == ("#E8E2D8", "#8B5A2B", "#FBFBFA")
    # sem madeira, o piso é a mais escura
    sem_madeira = [p for p in paleta if p.cor != "#8B5A2B"]
    assert cores_da_paleta(sem_madeira).piso == "#2E3440"
    assert cores_da_paleta([]).parede is None


def test_variacao_e_sugestoes_da_analise() -> None:
    analise = AnaliseFoto.model_validate({
        "estilo": "escandinavo", "descricao": "quarto claro com madeira",
        "cores": {"parede": "#EEEAE4", "piso": "#B08960"},
        "materiais": ["madeira clara", "linho"],
        "moveis": [
            {"tipo": "guarda_roupa", "descricao": "guarda-roupa de madeira escura com perfil",
             "cor": "#5C3F2B", "acabamento": "madeira_escura", "puxador": "perfil"},
            {"tipo": "cama", "descricao": "cama baixa de pés palito", "pes": "palito"},
            {"tipo": "abajur", "descricao": "não existe no cômodo", "cor": "#FFFFFF"},
        ],
    })  # fmt: skip
    comodo = [
        _movel("gr", "guarda_roupa", acabamento="madeira_escura"),  # já é madeira escura
        _movel("cama", "cama"),
    ]
    v = variacao_da_foto("quarto", "Da foto", analise.cores, analise.moveis, comodo, "teste")
    assert (v.cores.parede, v.cores.piso, v.cores.teto) == ("#EEEAE4", "#B08960", None)
    assert v.cores.moveis == {"guarda_roupa": "#5C3F2B"}  # abajur: o cômodo não tem
    ss = {(s.movel, s.campo, s.valor) for s in sugestoes(comodo, analise)}
    assert ("gr", "acabamento", "madeira_escura") not in ss  # já está assim
    assert ("gr", "puxador", "perfil") in ss
    # a cama do projeto não tem pés à mostra (só acabamento): pés da foto não viram sugestão
    assert not any(m == "cama" for m, _, _ in ss)
    assert ss == {("gr", "puxador", "perfil")}
    nomes = {s.campo: s.nome_valor for s in sugestoes(comodo, analise) if s.movel == "gr"}
    assert nomes["puxador"] == "Perfil de alumínio"


def test_opcoes_para_a_ia_vem_do_catalogo() -> None:
    o = opcoes_para_a_ia()
    assert "cama" in o["tipos_de_movel"] and "madeira_escura" in o["acabamentos"]
    assert set(o["puxadores"]) == {"barra", "botao", "perfil", "cava"}
