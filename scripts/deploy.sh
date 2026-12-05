#!/usr/bin/env bash
# Deploy to the Pi (TODO 7.2, ARCH §8): build here, sync, install, restart.
# No Node on the Pi. Safe to re-run; the SQLite DB and config live only on
# the Pi and are never overwritten (data/ excluded from rsync).
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PI_HOST="${PI_HOST:-pi@dashboard.local}"
PI_DIR="${PI_DIR:-/home/pi/dashboard}"

echo "[deploy] building frontend on the dev box"
cd "$REPO/frontend"
npm ci
npm run build

echo "[deploy] syncing repo to $PI_HOST:$PI_DIR"
ssh "$PI_HOST" "mkdir -p $PI_DIR"
rsync -az --delete \
  --exclude .git \
  --exclude .venv \
  --exclude node_modules \
  --exclude data \
  --exclude __pycache__ \
  --exclude .mypy_cache \
  --exclude .ruff_cache \
  "$REPO/" "$PI_HOST:$PI_DIR/"

echo "[deploy] installing server deps + restarting on the Pi"
ssh "$PI_HOST" bash -s <<'REMOTE'
set -euo pipefail
cd /home/pi/dashboard
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv
fi
.venv/bin/pip install --quiet -e . -r server/requirements-pi.txt
sudo systemctl restart dashboard
systemctl is-active --quiet dashboard && echo "[deploy] dashboard is active"
REMOTE

echo "[deploy] done."