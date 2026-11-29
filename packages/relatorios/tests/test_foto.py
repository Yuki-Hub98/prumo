"""Foto de referência: tipo, paleta e versão menor para a IA."""

from io import BytesIO

import pytest
from PIL import Image

from interiores_relatorios.foto import LADO_IA, FotoInvalidaError, paleta, para_ia, tipo_da_foto


def _foto(formato: str = "PNG", tamanho: tuple[int, int] = (400, 300)) -> bytes:
    """Parede bege (metade de cima), piso de madeira (1/3 de baixo), faixa grafite."""
    img = Image.new("RGB", tamanho, (232, 226, 216))
    w, h = tamanho
    img.paste((139, 90, 43), (0, 2 * h // 3, w, h))
    img.paste((46, 52, 64), (0, h // 2, w, 2 * h // 3))
    saida = BytesIO()
    img.save(saida, formato)
    return saida.getvalue()


def test_paleta_na_ordem_do_que_mais_aparece() -> None:
    cores = paleta(_foto())
    assert [c.cor for c in cores] == ["#E8E2D8", "#8B5A2B", "#2E3440"]
    assert [round(c.fracao, 2) for c in cores] == [0.5, 0.33, 0.17]
    assert paleta(_foto()) == cores  # sempre igual


def test_tipo_e_foto_invalida() -> None:
    assert tipo_da_foto(_foto("JPEG")) == "image/jpeg"
    assert tipo_da_foto(_foto("WEBP")) == "image/webp"
    with pytest.raises(FotoInvalidaError):
        tipo_da_foto(b"nao sou uma foto")
    with pytest.raises(FotoInvalidaError):
        tipo_da_foto(_foto("GIF"))


def test_para_ia_reduz_e_vira_jpeg() -> None:
    dados, mime = para_ia(_foto("PNG", (4000, 3000)))
    img = Image.open(BytesIO(dados))
    assert mime == "image/jpeg" and img.format == "JPEG" and max(img.size) == LADO_IA
