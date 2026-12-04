# On-Pi acceptance checklist (TODO 7.4)

Every line must be checked **on real hardware** (Pi 3 + Waveshare 7.5″ 800×480 panel +
owner's phone). Nothing here is verified by CI. Work top to bottom after a
`scripts/deploy.sh` run per `docs/DEPLOY.md`.

## Display & render

- [ ] Panel refreshes at exactly 800×480, no scaling artefacts (FR-2, FR-23).
- [ ] Only `#000`/`#fff` on the panel — no grey dithering of flat areas (FR-1).
- [ ] 60 s cadence holds with the render in the loop: timestamped reprints in
      `journalctl` ~1/min, no skipped ticks under normal load (FR-19).
- [ ] **Push to Dashboard** from the phone reprints in ~2 s (FR-19).

## Headroom & wear

- [ ] RSS headroom: web idle well under ~500 MB; render transient leaves
      >300 MB free (`ps -o rss= -p $(pgrep -f server.main)` before/during a
      render on the Pi 3's ~1 GB) (NFR-5).
- [ ] SD writes only on edits/renders — spot-check:
      `sudo fatrace -f W 2>/dev/null | grep dashboard.db` (or iostat delta) is
      quiet between reprints (NFR-4).

## Power behaviour

- [ ] Clean shutdown clears the panel to white: `sudo systemctl stop dashboard`
      → panel goes white (FR-21).
- [ ] Crash keeps the image: `kill -9` the process → panel holds the last
      board; `sudo systemctl start dashboard` resumes (FR-21).
- [ ] Reboot → service starts automatically, board prints (FR-22).

## Phone / editor

- [ ] PWA installs to the Home Screen from Safari, opens standalone (FR-8).
- [ ] Edit → save is immediate (kill the page right after an edit; the
      change survives) and appears on the board ≤60 s later (FR-19).
- [ ] Dark mode renders correctly and persists (FR-14).
- [ ] Capacity guard: 5th stock / 7th task shows the warning and never
      breaks the board layout (FR-3).

## Market data

- [ ] Prices update during a live session (market open) at the update
      cadence; chart period setting changes the sparkline window (FR-15).
- [ ] After market close the board freezes the last session's values
      (no oscillating "live" ticks) (FR-16).