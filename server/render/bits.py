"""Greyscale panel bitmaps shared by renderer & display.

The board page is designed strictly #000/#fff (FR-2), but the pipeline does
**not** binarize: renders arrive supersampled (renderer._SUPERSAMPLE) and are
filtered down to the panel size, kept as anti-aliased greyscale ("L") images.
The final 1-bit conversion happens panel-side — the vendor driver's
`getbuffer()` binarizes the frame itself, which the owner found yields a
cleaner, less zig-zagged image than a point threshold here (FR-20).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PIL import Image

if TYPE_CHECKING:  # pragma: no cover
    import pymupdf

__all__ = ["Bitmap", "to_bitmap", "to_bitmap_image"]

# The panel-ready bitmap type: PIL image in greyscale mode ("L").
Bitmap = Image.Image


def to_bitmap_image(img: Image.Image, size: tuple[int, int] | None = None) -> Bitmap:
    """Downscale (Lanczos) to the panel size, keeping anti-aliased greyscale.

    The supersampled anti-aliased edges survive the downscale as smooth grey
    gradients; the panel driver performs the final 1-bit conversion (FR-20).
    """
    if size is not None and img.size != size:
        img = img.resize(size, Image.Resampling.LANCZOS)
    return img.convert("L")


def to_bitmap(pix: pymupdf.Pixmap, size: tuple[int, int] | None = None) -> Bitmap:
    """Convert a rendered pixmap to a greyscale PIL image at panel size."""
    rgb = pix.samples
    img = Image.frombytes("RGB", (pix.width, pix.height), rgb)
    return to_bitmap_image(img, size)
