"""1-bit conversion (FR-20) and the bitmap type shared by renderer & display.

The board page is designed strictly #000/#fff, so a point threshold is enough
— no dithering (FR-2/FR-20 prefer design over dither).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PIL import Image

if TYPE_CHECKING:  # pragma: no cover
    import pymupdf

__all__ = ["Bitmap", "to_1bit"]

# The panel-ready bitmap type: PIL image in 1-bit mode ("1").
Bitmap = Image.Image


def to_1bit(pix: pymupdf.Pixmap) -> Bitmap:
    """Point-threshold a rendered pixmap to a 1-bit PIL image (FR-20).

    50 % luminance threshold; anti-aliased edges resolve to the nearer pure.
    """
    rgb = pix.samples
    img = Image.frombytes("RGB", (pix.width, pix.height), rgb)
    return img.convert("1", dither=Image.Dither.NONE)
