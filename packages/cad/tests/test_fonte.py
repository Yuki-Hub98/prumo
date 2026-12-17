"""O texto dos desenhos não pode depender das fontes instaladas na máquina."""

from pathlib import Path

import matplotlib
import pytest
from ezdxf.fonts import fonts
from ezdxf.fonts.font_manager import FontManager

from interiores_cad.estilo import FONTE, registrar_fonte
from interiores_cad.pdf import montar_figura, pdf_de_folhas
from interiores_cad.planta import desenhar_planta
from interiores_core.carregar import carregar


def test_maquina_sem_nenhuma_fonte(monkeypatch: pytest.MonkeyPatch) -> None:
    vazio = FontManager()  # como no contêiner do deploy
    monkeypatch.setattr(fonts, "font_manager", vazio)
    assert not vazio.has_font(FONTE)
    registrar_fonte()
    assert vazio.has_font(FONTE)
    nome = vazio.get_ttf_font(FONTE)["name"].getDebugName(4)
    assert nome == "DejaVu Sans"
    assert (Path(matplotlib.get_data_path()) / "fonts" / "ttf" / FONTE).is_file()


def test_pdf_escreve_texto_em_vez_de_desenhar_cada_letra() -> None:
    """Letra como contorno: um minuto e 37 MB na casa toda (o deploy desistia de esperar)."""
    casa = carregar(Path(__file__).resolve().parents[3] / "projetos" / "casa-varanda")
    fig = montar_figura(desenhar_planta(casa, "superior", "varanda"))
    textos = {t.get_text(): t for t in fig.axes[0].texts}
    assert {"Varanda / Área gourmet", "8500", "Cadeira"} <= set(textos)
    # 3,5 mm de maiúscula no papel = corpo de 13,6 pontos
    assert textos["Varanda / Área gourmet"].get_fontsize() == pytest.approx(13.6, abs=0.1)
    assert len(pdf_de_folhas([desenhar_planta(casa, "superior", "varanda")], "x")) < 100_000
