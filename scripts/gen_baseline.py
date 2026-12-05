#!/usr/bin/env python3
"""Generate the committed Chromium baseline of the mockup stage (TODO 3.6).

Renders `ui_design/dashboard.html` (host chrome hidden) at exactly 800x480 in
headless Chromium and saves `server/render/baseline/dashboard.png` — the
oracle image `scripts/parity.py` diffs the production WeasyPrint render
against. The Chromium shot mechanics are shared with `ChromiumRenderer` via
`server.render.chromium` (Q2.1), so the baseline generator and the oracle can
no longer drift. Regenerating requires network access (the mockup pulls Inter
and IBM Plex Mono from Google Fonts).
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

from server.render.chromium import chromium_screenshot
from server.render.renderer import SUPERSAMPLE, RenderError

REPO = Path(__file__).resolve().parents[1]

MOCKUP = REPO / "ui_design" / "dashboard.html"
BASELINE = REPO / "server" / "render" / "baseline" / "dashboard.png"
_WIDTH, _HEIGHT = 800, 480

_HIDE_CHROME = """<style>
/* parity baseline: stage only, no host presentation */
.chrome{ display:none !important; }
html,body{ background:#fff !important; }
</style>
</body>"""


def main() -> int:
    html = MOCKUP.read_text(encoding="utf-8").replace("</body>", _HIDE_CHROME)
    BASELINE.parent.mkdir(parents=True, exist_ok=True)
    try:
        shot = chromium_screenshot(
            html,
            BASELINE,
            _WIDTH,
            _HEIGHT,
            scale=SUPERSAMPLE,
            timeout_s=120.0,  # webfonts over the network need slack
            virtual_time_budget_ms=20000,  # wait for Google webfonts
        )
    except RenderError as exc:
        print(f"baseline generation failed: {exc}", file=sys.stderr)
        return 1
    img = shot.resize((_WIDTH, _HEIGHT), Image.Resampling.LANCZOS).convert(
        "1", dither=Image.Dither.NONE
    )
    img.save(BASELINE)
    print(f"baseline written: {BASELINE} (800x480, 1-bit)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
