"""1-bit conversion (FR-20) and the bitmap type shared by renderer & display.

The board page is designed strictly #000/#fff, so a point threshold is enough
— no dithering (FR-2/FR-20 prefer design over dither). Renders arrive
supersampled (renderer._SUPERSAMPLE) and are box-filtered down to the panel
size first: at 1:1 the threshold turns every anti-aliased edge into a hard
jag, while a 3x-downsampled edge keeps a clean 50 % crossing — diagonals stay
straight and small type stays readable.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PIL import Image

if TYPE_CHECKING:  # pragma: no cover
    import pymupdf

__all__ = ["Bitmap", "to_1bit", "to_1bit_image"]

# The panel-ready bitmap type: PIL image in 1-bit mode ("1").
Bitmap = Image.Image


def to_1bit_image(img: Image.Image, size: tuple[int, int] | None = None) -> Bitmap:
    """Downscale (box/Lanczos) to the panel size, then point-threshold (FR-20).

    50 % luminance threshold; anti-aliased edges resolve to the nearer pure.
    """
    if size is not None and img.size != size:
        img = img.resize(size, Image.Resampling.LANCZOS)
    return img.convert("1", dither=Image.Dither.NONE)


def to_1bit(pix: pymupdf.Pixmap, size: tuple[int, int] | None = None) -> Bitmap:
    """Point-threshold a rendered pixmap to a 1-bit PIL image (FR-20)."""
    rgb = pix.samples
    img = Image.frombytes("RGB", (pix.width, pix.height), rgb)
    return to_1bit_image(img, size)
