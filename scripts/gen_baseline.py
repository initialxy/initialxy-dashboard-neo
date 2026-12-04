#!/usr/bin/env python3
"""Generate the committed Chromium baseline of the mockup stage (TODO 3.6).

Renders `ui_design/dashboard.html` (host chrome hidden) at exactly 800x480 in
headless Chromium and saves `server/render/baseline/dashboard.png` — the
oracle image `scripts/parity.py` diffs the production WeasyPrint render
against. Regenerating requires network access (the mockup pulls Inter and
IBM Plex Mono from Google Fonts).
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
MOCKUP = REPO / "ui_design" / "dashboard.html"
BASELINE = REPO / "server" / "render" / "baseline" / "dashboard.png"

_HIDE_CHROME = """<style>
/* parity baseline: stage only, no host presentation */
.chrome{ display:none !important; }
html,body{ background:#fff !important; }
</style>
</body>"""


def main() -> int:
    chrome = shutil.which("google-chrome-stable") or shutil.which("chromium")
    if chrome is None:
        print("no Chromium binary found", file=sys.stderr)
        return 1
    html = MOCKUP.read_text(encoding="utf-8").replace("</body>", _HIDE_CHROME)
    with tempfile.TemporaryDirectory(prefix="dash-baseline-") as tmp:
        page = Path(tmp) / "dashboard.html"
        page.write_text(html, encoding="utf-8")
        BASELINE.parent.mkdir(parents=True, exist_ok=True)
        cmd = [
            chrome,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--hide-scrollbars",
            "--force-device-scale-factor=1",
            f"--user-data-dir={tmp}/profile",
            "--window-size=800,480",
            "--virtual-time-budget=20000",  # wait for Google webfonts
            f"--screenshot={BASELINE}",
            f"file://{page}",
        ]
        subprocess.run(cmd, check=True, capture_output=True, timeout=120)
    from PIL import Image

    with Image.open(BASELINE) as img:
        print(f"baseline written: {BASELINE} ({img.size[0]}x{img.size[1]})")
        if img.size != (800, 480):
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
