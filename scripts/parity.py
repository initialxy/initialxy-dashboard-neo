#!/usr/bin/env python3
"""Parity gate (TODO 3.6): production WeasyPrint render vs Chromium mockup baseline.

Renders the production board from the mockup-parity fixture (scripts/
parity_fixture.py), binarizes both images (production arrives as anti-
aliased greyscale; the baseline is 1-bit) and reports the differing-pixel
fraction — plus a per-band breakdown to localise regressions.
Exits non-zero when the diff exceeds `--max-diff` (default set once the tool
is calibrated against the committed baseline).

Usage (from the repo root — `scripts` is a namespace package, so `-m` and
no sys.path hacks; the server package comes from the editable install):
    .venv/bin/python -m scripts.gen_baseline   # once, needs network (webfonts)
    .venv/bin/python -m scripts.parity [--max-diff 0.10]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageChops

from scripts.parity_fixture import NOW, parity_doc, parity_snapshots
from server.config import load_config
from server.render.board import TEMPLATE_DIR, board_html
from server.render.renderer import WeasyPrintRenderer

REPO = Path(__file__).resolve().parents[1]

BASELINE = REPO / "server" / "render" / "baseline" / "dashboard.png"
DIFF_OUT = REPO / "data" / "parity_diff.png"


def _diff_report(prod: Image.Image, base: Image.Image) -> float:
    # production is anti-aliased greyscale (FR-20: the panel driver binarizes);
    # the baseline is 1-bit — normalize both to hard black/white so the diff
    # measures layout, not edge softness
    a = prod.convert("L").point(lambda p: 255 if p >= 128 else 0)
    b = base.convert("L")
    d = ImageChops.difference(a, b)
    hist = d.histogram()
    total = prod.width * prod.height
    differing = total - hist[0]
    bands = 8
    print(f"  differing pixels: {differing}/{total} = {differing / total:.2%}")
    band_h = prod.height // bands
    for i in range(bands):
        crop = d.crop(
            (0, i * band_h, prod.width, (i + 1) * band_h if i < bands - 1 else prod.height)
        )
        ch = crop.histogram()
        n = crop.width * crop.height
        band_diff = n - ch[0]
        print(f"    band {i} (y {i * band_h:>3}-{(i + 1) * band_h:>3}): {band_diff / n:6.2%}")
    # visualise: black = differing pixel on white
    viz = d.point(lambda p: 255 if p else 0).convert("1")
    DIFF_OUT.parent.mkdir(parents=True, exist_ok=True)
    viz.save(DIFF_OUT)
    print(f"  diff image: {DIFF_OUT}")
    return differing / total


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-diff", type=float, default=0.05)
    args = parser.parse_args()

    config = load_config(REPO / "config.json")
    html = board_html(parity_doc(), parity_snapshots(), NOW, config)
    renderer = WeasyPrintRenderer(base_url=TEMPLATE_DIR)
    prod = renderer.render(html, config.panel.width, config.panel.height)

    if not BASELINE.exists():
        print(
            f"baseline missing: {BASELINE} — run .venv/bin/python -m scripts.gen_baseline first",
            file=sys.stderr,
        )
        return 1
    with Image.open(BASELINE) as img:
        base = img.convert("RGB").convert("1")
        if base.size != prod.size:
            print(f"baseline {base.size} != render {prod.size}", file=sys.stderr)
            return 1

    print("parity: production (WeasyPrint) vs baseline (Chromium mockup)")
    ratio = _diff_report(prod, base)
    ok = ratio <= args.max_diff
    print(f"  threshold {args.max_diff:.0%}: {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
