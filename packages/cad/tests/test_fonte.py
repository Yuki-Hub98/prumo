"""O texto dos desenhos não pode depender das fontes instaladas na máquina."""

from pathlib import Path

import matplotlib
import pytest
from ezdxf.fonts import fonts
from ezdxf.fonts.font_manager import FontManager

from interiores_cad.estilo import FONTE, registrar_fonte


def test_maquina_sem_nenhuma_fonte(monkeypatch: pytest.MonkeyPatch) -> None:
    vazio = FontManager()  # como no contêiner do deploy
    monkeypatch.setattr(fonts, "font_manager", vazio)
    assert not vazio.has_font(FONTE)
    registrar_fonte()
    assert vazio.has_font(FONTE)
    nome = vazio.get_ttf_font(FONTE)["name"].getDebugName(4)
    assert nome == "DejaVu Sans"
    assert (Path(matplotlib.get_data_path()) / "fonts" / "ttf" / FONTE).is_file()
