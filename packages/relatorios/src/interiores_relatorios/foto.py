"""Foto de referência: conferir, tirar a paleta e preparar para a IA de visão.

A paleta é tirada aqui (Pillow, local, sem serviço externo); o que cada cor vira no projeto é
regra do core (:mod:`interiores_core.referencias`).
"""

from __future__ import annotations

from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError

from interiores_core.referencias import CorDaFoto

TIPOS = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}
"""Formatos aceitos e o tipo (MIME) de cada um."""
LADO_IA = 1568
"""Lado maior (px) da foto mandada para a IA: acima disso o modelo reduz de qualquer jeito,
e a foto menor custa menos tokens."""
CORES = 6
PIXELS_MAXIMO = 50_000_000
"""Maior foto aceita aberta. Um arquivo pequeno pode abrir em gigabytes de memória de propósito."""


class FotoInvalidaError(ValueError):
    """O arquivo não é uma foto JPEG, PNG ou WebP legível."""


def _abrir(dados: bytes) -> Image.Image:
    try:
        # só os formatos aceitos: os outros leitores do Pillow nem são chamados
        img = Image.open(BytesIO(dados), formats=list(TIPOS))
        if img.width * img.height > PIXELS_MAXIMO:
            milhoes = PIXELS_MAXIMO // 1_000_000
            raise FotoInvalidaError(f"foto com mais de {milhoes} megapixels: diminua antes")
        img.load()
    except (
        UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError,
    ) as e:  # fmt: skip
        raise FotoInvalidaError("não é uma imagem que dê para abrir (use JPEG, PNG ou WebP)") from e
    return img


def tipo_da_foto(dados: bytes) -> str:
    """MIME da foto pelo conteúdo (não pelo nome); erro se não for uma foto aceita."""
    return TIPOS[str(_abrir(dados).format)]


def paleta(dados: bytes, cores: int = CORES) -> list[CorDaFoto]:
    """As ``cores`` cores principais da foto, da que mais aparece para a que menos.

    Reduz a foto, separa em 2 × ``cores`` tons (corte pela mediana) e junta os parecidos;
    sempre o mesmo resultado para a mesma foto."""
    img = ImageOps.exif_transpose(_abrir(dados)).convert("RGB")
    img.thumbnail((200, 200))
    reduzida = img.quantize(colors=cores * 2, method=Image.Quantize.MEDIANCUT)
    pal = reduzida.getpalette() or []
    contagem = sorted(reduzida.getcolors() or [], reverse=True)
    total = sum(n for n, _ in contagem) or 1
    juntas: list[tuple[tuple[int, int, int], int]] = []
    for n, indice in contagem:
        i = int(indice)  # type: ignore[call-overload]  # imagem "P": o índice na paleta
        rgb = (pal[3 * i], pal[3 * i + 1], pal[3 * i + 2])
        perto = next(
            (
                k
                for k, (c, _) in enumerate(juntas)
                if sum(abs(a - b) for a, b in zip(c, rgb, strict=True)) < 40
            ),
            None,
        )
        if perto is None:
            juntas.append((rgb, n))
        else:
            c, m = juntas[perto]
            juntas[perto] = (c, m + n)
    juntas.sort(key=lambda x: -x[1])
    return [
        CorDaFoto(cor="#{:02X}{:02X}{:02X}".format(*c), fracao=round(n / total, 3))
        for c, n in juntas[:cores]
    ]


def para_ia(dados: bytes) -> tuple[bytes, str]:
    """A foto em JPEG com no máximo ``LADO_IA`` px no lado maior (girada pelo EXIF)."""
    img = ImageOps.exif_transpose(_abrir(dados)).convert("RGB")
    img.thumbnail((LADO_IA, LADO_IA))
    saida = BytesIO()
    img.save(saida, "JPEG", quality=85)
    return saida.getvalue(), "image/jpeg"
