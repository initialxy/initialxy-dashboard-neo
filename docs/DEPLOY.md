# Deploying to the Pi (TODO 7.3, FR-22)

Everything below was written for a **fresh Raspberry Pi OS (Bookworm) on a Pi 3** with a
Waveshare 7.5″ e-ink panel. From a fresh OS image, following this doc top to bottom, the
dashboard runs at boot.

## 1. OS + interfaces

```bash
sudo raspi-config
# Interface Options → SPI: Enable
# Interface Options → SSH: Enable (if headless)
sudo reboot
```

## 2. System packages (WeasyPrint needs pango/cairo; no Chromium)

```bash
sudo apt update
sudo apt install -y python3-venv python3-pip rsync \
  libpango-1.0-0 libpangocairo-1.0-0 libcairo2 libgdk-pixbuf-2.0-0 \
  shared-mime-info
```

Chromium is **not** installed on the Pi — the headless-Chromium parity oracle runs on the dev
box/CI only (ARCH §8). Fonts ship committed in `server/render/template/fonts/`; no font
packages needed.

## 3. Application user + directory

```bash
sudo mkdir -p /home/pi/dashboard && sudo chown pi:pi /home/pi/dashboard
```

## 4. Deploy (from the dev box)

```bash
# one-time, per dev box: trust the Pi's host key interactively, then:
PI_HOST=pi@dashboard.local bash scripts/deploy.sh
```

`scripts/deploy.sh` builds the frontend here (`npm ci && npm run build`), rsyncs the repo to
`/home/pi/dashboard` (**`data/` is excluded — the Pi's SQLite DB is never touched**), creates
the venv, installs the server package editable (`pip install -e .` — runtime dependencies
live in `pyproject.toml`, the single source of truth) plus `server/requirements-pi.txt`
(the vendor e-paper stack: `waveshare-epaper`, `spidev`, `gpiozero`, `lgpio`, `RPi.GPIO`)
and restarts the service.

> `config.json` is versioned and synced with the repo — panel resolution, timezone and port
> belong in git. Edit it on the dev box, not on the Pi.

## 5. Service

```bash
sudo cp systemd/dashboard.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable dashboard     # start at boot
sudo systemctl start dashboard
systemctl status dashboard          # should be: active (running)
```

- `Restart=on-failure` — a crash restarts within 5 s.
- Clean shutdown (`systemctl stop`) sends SIGTERM; `server/main.py` traps it, stops the
  scheduler and **clears the panel to white** (FR-21). A crash or power loss leaves the last
  rendered image on the panel — e-paper holds state, that is the power-safe behaviour.

## 6. Smoke test

```bash
# on the Pi:
curl -s localhost:8010/api/dashboard | head -c 200   # JSON document
journalctl -u dashboard -n 20                        # render + scheduler lines
```

From the phone (same LAN): open `http://dashboard.local:8010/` (or the Pi's IP), add the PWA
to the Home Screen, make an edit — the board reprints within 60 s; **Push to Dashboard**
reprints immediately.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Panel stays blank / import error on `epaper`/`gpiozero` | SPI not enabled (`raspi-config`), reboot; deps via `requirements-pi.txt` |
| `ImportError: _cairo` | missing apt packages from step 2 |
| Board renders but wrong resolution | check `config.json` panel profile (FR-23) |
| Service restart-looping | `journalctl -u dashboard -e`; with `--once` it exits by design after one render |