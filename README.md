# initialxy-dashboard-neo

[![CI](https://github.com/initialxy/initialxy-dashboard-neo/actions/workflows/ci.yml/badge.svg)](https://github.com/initialxy/initialxy-dashboard-neo/actions/workflows/ci.yml)

![Dashboard on the e-ink panel](docs/images/board.jpg)

An always-on personal dashboard on a 1-bit e-ink display: the date and a live clock, stock
prices with sparklines, and a task list — reprinted every 60 seconds on a
**Waveshare 7.5″ 800×480 e-paper panel** driven by a **Raspberry Pi 3**, and configured from a
phone over the home LAN.

It is the spiritual successor of
[`initialxy-dashboard`](https://github.com/initialxy/initialxy-dashboard), rebuilt around two
independent frontends:

- **Board page** — a lean, zero-JavaScript HTML composition rendered server-side to a 1-bit
  image (WeasyPrint → threshold → e-paper). The browser is a printer, not a layout engine.
- **Editor PWA** — an installable React app (Vite + Tailwind + shadcn) for the phone: edit
  stocks and tasks, pick chart period / clock format / theme, and hit **Push to Dashboard** to
  force an immediate reprint. Every edit saves instantly; the board picks it up on the next
  60 s cycle.

One FastAPI process on the Pi serves both, backed by SQLite (WAL, bounded writes) and a
swappable market-data provider (yfinance behind a `MarketProvider` protocol).

**Stack:** Python 3.13 + FastAPI + WeasyPrint · React 19 + TypeScript (strict) + Vite ·
SQLite · fully typed OpenAPI contract across the Python↔TypeScript boundary.

## Gallery

The board on the panel, and the editor PWA from the phone:

<table>
  <tr>
    <td align="center"><a href="docs/images/editor_dark.png"><img src="docs/images/editor_dark.png" width="260" alt="Editor — dark mode"></a><br><sub>Editor · dark</sub></td>
    <td align="center"><a href="docs/images/editor_light.png"><img src="docs/images/editor_light.png" width="260" alt="Editor — light mode"></a><br><sub>Editor · light</sub></td>
    <td align="center"><a href="docs/images/settings_dark.png"><img src="docs/images/settings_dark.png" width="260" alt="Settings screen"></a><br><sub>Settings</sub></td>
  </tr>
  <tr>
    <td align="center"><a href="docs/images/add_stock_dark.png"><img src="docs/images/add_stock_dark.png" width="260" alt="Add Stock screen"></a><br><sub>Add stock · symbol search</sub></td>
    <td align="center"><a href="docs/images/add_task_dark.png"><img src="docs/images/add_task_dark.png" width="260" alt="Add Task screen"></a><br><sub>Add task · due date</sub></td>
  </tr>
</table>

## Documentation

| Path | What |
|---|---|
| [`docs/PRD.md`](docs/PRD.md) | Requirements — the contract (FR/NFR lists). |
| [`docs/ARCH_DESIGN.md`](docs/ARCH_DESIGN.md) | Technical design: stack, components, render pipeline, API, storage. |
| [`docs/EDITOR_UI.md`](docs/EDITOR_UI.md) | Editor component architecture and design tokens. |
| [`docs/DEPLOY.md`](docs/DEPLOY.md) | Full step-by-step Pi deployment guide. |
| [`docs/ON_PI_CHECKLIST.md`](docs/ON_PI_CHECKLIST.md) | On-hardware acceptance checklist. |
| [`ui_design/`](ui_design/) | Look-&-feel mockups — source of truth for appearance only. |
| [`TODO.md`](TODO.md) | Checkable implementation plan, milestone by milestone. |

## License

Released under the [MIT License](LICENSE).

## Install (development)

Requires **Python 3.13+** and **Node 20+**.

```bash
git clone https://github.com/initialxy/initialxy-dashboard-neo.git
cd initialxy-dashboard-neo

# 1. Python environment + server deps
python3.13 -m venv .venv
.venv/bin/pip install -r server/requirements.txt

# 2. Frontend deps + production build (the server serves frontend/dist)
cd frontend && npm ci && npm run build && cd ..

# 3. Generate the typed API contract (frontend/src/api/schema.d.ts)
bash scripts/gen_api.sh

# 4. Enable the pre-commit hook (ruff + mypy --strict + prettier/eslint + tsc)
bash scripts/install-hooks.sh
```

WeasyPrint needs the system Pango/Cairo libraries. On Debian/Ubuntu:

```bash
sudo apt install -y libpango-1.0-0 libpangocairo-1.0-0 libcairo2 libgdk-pixbuf-2.0-0 shared-mime-info
```

## Run the dev server

Headless mode — no e-paper required; the board renders to `data/board.png` instead of GPIO:

```bash
.venv/bin/python -m server.main --no-display
```

This starts everything on **http://localhost:8010** (`port` in `config.json`):

| URL | What |
|---|---|
| `http://localhost:8010/` | The editor PWA (serves the built `frontend/dist`) |
| `http://localhost:8010/board` | The board page HTML (what the renderer prints) |
| `http://localhost:8010/api/dashboard` | The JSON document (stocks/tasks/settings) |

Useful flags: `--once` renders a single board and exits · `--static` uses bundled fixture
market data instead of yfinance · `--config`/`--db` point elsewhere · `--png` chooses the
output image path.

For frontend work with hot reload, run Vite alongside (it proxies `/api` and `/board` to
:8010):

```bash
cd frontend && npm run dev    # http://localhost:5173
```

After changing any Pydantic model or route, regenerate the contract and verify no drift:

```bash
bash scripts/gen_api.sh && bash scripts/check_contract.sh
```

## Checks

```bash
bash scripts/check.sh          # ruff (format+lint) + mypy --strict
.venv/bin/python -m pytest server/tests
python3 scripts/parity.py      # production render vs Chromium mockup baseline
```

All three (plus the frontend gates) run on every commit via the pre-commit hook and in
[CI](.github/workflows/ci.yml).

## Deploy (Raspberry Pi)

The full guide lives in [`docs/DEPLOY.md`](docs/DEPLOY.md); the short version, from a fresh
Raspberry Pi OS (Bookworm) on a Pi 3 with SPI enabled (`raspi-config` → Interface Options →
SPI) and the system packages from the install section above:

```bash
# from the dev box: build, rsync, install Pi deps, restart the service
PI_HOST=pi@dashboard.local bash scripts/deploy.sh

# on the Pi: install + enable the systemd service
sudo cp systemd/dashboard.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now dashboard
systemctl status dashboard       # active (running)
```

### Test run before installing the service

You don't need systemd to try it out. After `deploy.sh` has synced the repo and venv (its
final `systemctl restart` step fails harmlessly if the unit isn't installed yet), run the
exact command the service would run, in the foreground:

```bash
# on the Pi
cd /home/pi/dashboard
.venv/bin/python -m server.main --config config.json
```

Full stack: LAN API on :8010, 60 s scheduler, e-paper output, logs in your terminal.
**Ctrl-C stops it** and clears the panel to white (the clean-shutdown trap in
`server/main.py`). Lighter checks first, if you want:

```bash
# render one board to data/board.png — no server, no panel writes
.venv/bin/python -m server.main --once --no-display

# same, with bundled fixture market data (no yfinance/network)
.venv/bin/python -m server.main --once --no-display --static

# API + PWA + scheduler, panel swapped for a PNG writer (dev-box style)
.venv/bin/python -m server.main --no-display
```

To survive closing the SSH session during testing (still not a service):

```bash
nohup .venv/bin/python -m server.main --config config.json > ~/dashboard.log 2>&1 &
# stop later with:  pkill -f server.main   (SIGTERM clears the panel)
```

Caveat: without `Restart=on-failure` a crash stays down until you restart it manually —
that's what the unit is for.

Notes:

- `scripts/deploy.sh` **excludes `data/`** — the Pi's SQLite database is never overwritten.
- `config.json` is versioned: panel model/resolution, timezones and port belong in git.
- Clean shutdown (`systemctl stop`) clears the panel to white; a crash or power loss leaves
  the last image on the panel — e-paper holds state (power-safe by design).
- From the phone on the same LAN: open `http://dashboard.local:8010/`, add the PWA to the
  Home Screen, and edit away — the board reprints within 60 s, or immediately on
  **Push to Dashboard**.
