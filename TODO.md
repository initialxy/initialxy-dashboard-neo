# TODO — execution plan

**Status:** Implementation plan. Requirements and technical design are settled; this file is
the checkable work list from here.
**How to use:** check items off as they land; each item carries enough context (doc section,
file path, key values, acceptance bar) to start without re-deriving decisions. If an item
changes a settled decision, update the governing doc **first** (sync agreement in
[`AGENTS.md`](AGENTS.md)), then the code.

## Context map — which doc governs what

| Doc | Governs |
|---|---|
| [`docs/PRD.md`](docs/PRD.md) | Requirements: FR-1…23, NFR-1…8, component requirements A-1…A-6. The contract. |
| [`docs/ARCH_DESIGN.md`](docs/ARCH_DESIGN.md) | Technical design: stack (§0), component map & repo layout (§2), data flows (§3), render pipeline (§4), API (§5), storage/config schemas (§6), SD budget (§7), deploy (§8), risks (§10), test story (§11). |
| [`docs/EDITOR_UI.md`](docs/EDITOR_UI.md) | Editor PWA component architecture: theme token mapping (§1), shadcn adoption (§2), mock→component map (§3), composite inventory (§4), screens (§5), guardrails (§6). |
| [`ui_design/`](ui_design/index.html) | Look & feel **only** — dashboard mockup + token spec §03, editor mockups + token spec §04. Never a code base. |
| [`AGENTS.md`](AGENTS.md) | Hard constraints, working agreements, sync rules. |

## Key facts quick reference (values, not decisions — re-derive from docs if unsure)

- Panel: Waveshare 7.5″, **800×480 guaranteed**, 1-bit; resolution is config (`config.json` → `panel`), FR-23.
- Capacity: **4 stocks / 6 tasks** on board; editor warns and dims overflow (FR-3/FR-10).
- Cadence: full reprint every **60 s**, wall-clock phase-locked 1 s past each minute (original's shape, minus its 10 s renderer settle); Push = immediate reprint, saves nothing (FR-11/FR-19).
- Render: WeasyPrint `HTML(string=html, base_url=REPO).render()` → `write_pdf()` bytes → `pymupdf …get_pixmap(dpi=96)` → exact panel px; ~1.19 s / 109 MB on dev box; guard ~15 s timeout; failures keep last image (FR-21).
- SVG charts: **presentation attributes** (`fill=`, `stroke=`, `stroke-dasharray="1 5"`), never CSS-class styling; stripe gradient uses **expanded stops** (`#000 0, #000 4px, #fff 4px, #fff 8px`).
- Storage: SQLite `data/dashboard.db`, WAL + `synchronous=NORMAL`, `PRAGMA user_version` migrations; one transaction per edit; market/search data in-memory only (NFR-2, §6).
- API: plain JSON, same-origin, no CORS/auth; list-replace `PUT`s; errors `{ "error": … }` (§5).
- Server: one asyncio process (FastAPI + uvicorn), port **8010** from `config.json`; systemd supervised; `--no-display` swaps A-1 for a PNG writer.
- Python **3.13** on the Pi; `python3.13` for venvs. Frontend: React 19 + Vite + Tailwind v4 + shadcn/ui, built off-device, served static.

## Order & dependencies

M0 → M1 → (M2, M3 in parallel) → M4 → M5 → M6 → M7 → M8. M5 needs M2+M3+M4 interfaces
(protocols), not their hardware tests; M6 needs M5's OpenAPI artifacts; M7 needs everything.
M0/M1 items are prerequisites for everything else — do them first.

---

## M0 — Repo foundation

- [x] **0.1 Expand `.gitignore`** — was `_shots/` only. Add: `data/`, `.venv/`, `__pycache__/`, `*.pyc`, `.pytest_cache/`, `node_modules/`, `frontend/dist/`, `*.tsbuildinfo`. (Done with this plan's commit.)
- [x] **0.2 Refresh root `README.md`** — stale line "Technical design … follows" is false; point at `docs/PRD.md`, `docs/ARCH_DESIGN.md`, `docs/EDITOR_UI.md`, `TODO.md`. (Done with this plan's commit.)
- [x] **0.3 Python env + deps** — `.venv` via `python3.13`; `server/requirements.txt` (dev: fastapi, uvicorn, pydantic, jinja2, weasyprint, pymupdf, yfinance, openapi-typescript CLI is npm-side, pytest) and `server/requirements-pi.txt` adding `waveshare-epaper` + RPi GPIO bits. Vendor driver must be imported **guarded/lazily** so dev boxes never need it (ARCH §2 `NoDisplay` impl). Acceptance: `python3.13 -m venv .venv && .venv/bin/pip install -r server/requirements.txt` clean on dev box; `import server.display` works without the vendor package.
- [x] **0.4 Repo skeleton** — create ARCH §2 layout: `server/{display,market,render/template,render/template/fonts}/`, `frontend/`, `scripts/`, `systemd/`, `config.json` (defaults per §6), `data/.gitkeep`. Acceptance: tree matches ARCH §2 diagram.
- [x] **0.5 Frontend scaffold** — Vite + React 19 + TS in `frontend/`; Tailwind v4 via `@tailwindcss/vite`; `npx shadcn@latest init` (components land in `src/components/ui/`); `next-themes`; `@dnd-kit/*`; npm scripts: `dev` (proxy `/api` + `/board` → `http://localhost:8010`), `build`, `typecheck`, `lint` (eslint flat config), `format` / `format:check` (prettier), `gen:api`; dev deps: `eslint`, `prettier`, `typescript-eslint`. Acceptance: `npm run build`, `lint`, `format:check`, `typecheck` green with empty app. `frontend/tsconfig*.json` from day one is at maximum strictness (NFR-8): `strict: true` + `noUncheckedIndexedAccess` + `exactOptionalPropertyTypes`, `noImplicitAny`; no `any` allowed in review.
- [x] **0.6 Python static gates (NFR-8)** — `pyproject.toml` with mypy `--strict` config (`disallow_any_explicit`, `warn_unused_ignores`, `extra_checks`) and a strict ruff config (`select` incl. `ANN`, `B`, `RUF`; no blanket per-file ignores); ruff is also the **formatter** (`ruff format`, line-length per config — no black/isort). Scripts: `scripts/check.sh` runs `ruff format --check && ruff check && mypy server`. `type: ignore` requires an inline justification comment (enforced by `warn_unused_ignores` + review). Acceptance: on the M0 skeleton, `scripts/check.sh` green; CI-able as a single command.
- [x] **0.7 Commit hook (NFR-8)** — wire the versioned `.githooks/pre-commit` (already committed: ruff format + `ruff check --fix` + mypy `--strict` on staged Python; prettier + eslint `--fix` + `tsc --noEmit` on staged TS; degrades to warning when tooling absent) via `scripts/install-hooks.sh` (`git config core.hooksPath .githooks`). Acceptance: after running the script, `git config core.hooksPath` prints `.githooks`, and a staged badly-formatted/untyped file is reformatted/fixed and re-staged or the commit fails with the lint/type error. Also auto-wire it: `frontend/package.json` gets a `postinstall` script that runs `scripts/install-hooks.sh`, so `npm install` in `frontend/` enables the hook without manual steps (script is cwd-independent via `git rev-parse --show-toplevel`).

## M1 — Contracts & storage (A-5)

- [x] **1.1 Pydantic models + config schema** — ARCH §6: `Stock{symbol}`, `Task{title, due}`, `Settings{clockFormat: "24h"|"12h", chartPeriod: "1D"|"7D"|"30D"}`, dashboard doc with `version`; `config.json` fields per §6 (`port`, `dashboardTimeZone`, `dateFormat` strftime, `market{open,close,timeZone}`, `panel{model,width,height}`). Validation at load: IANA id via `zoneinfo`, strftime compiles, panel w/h > 0. Acceptance: models double as FastAPI request/response types; invalid config raises with a clear message.
- [x] **1.2 `server/store.py`** — SQLite per §6 verbatim (`stocks(ord,symbol)`, `tasks(ord,title,due)`, `settings(key,value)`); WAL + `synchronous=NORMAL`; `user_version` migrations; **one transaction per list-replace**; `get_doc()` materializes the logical doc (NFR-7). Acceptance: pytest on temp DB — atomicity (simulate failure mid-transaction → prior state intact), order preserved across reorder, settings round-trip.
- [x] **1.3 `server/config.py`** — load/validate per 1.1; defaults = §6 example (port 8010, `America/Los_Angeles`, `%a %b %d`, market 09:30–16:00 `America/New_York`, panel 800×480). Acceptance: pytest config validation cases.

## M2 — Market data (A-3)

- [x] **2.1 `MarketProvider` protocol + `StaticProvider`** — protocol: snapshot(symbols, period) → `{price, prevClose, history[]}` per FR-15; search(q) → `{symbol, name, exchange}` per FR-18 (identity only). Change value computed per period semantics (1D vs prev close; 7D/30D period change). `StaticProvider` serves committed fixtures for dev/CI (ARCH §9 Q3). Acceptance: pytest — history shapes per period; change math both semantics.
- [x] **2.2 `YFinanceProvider` + fetch discipline (FR-17)** — ≥275 s between updates while session open; ≥30 s between symbol-set refetches; **frozen when market closed** (weekdays in `market.timeZone`, open/close from config); in-memory last-good snapshot (cold start ⇒ NO DATA, FR-7). Acceptance: pytest with fake clock — freeze/refetch gates, last-good fallback on provider error.
- [x] **2.3 Search cache** — last 100 results, 12 h TTL, in-memory (ARCH §5/§6). Acceptance: TTL + cap tests; no disk writes.

## M3 — Board page & renderer (A-2)

- [x] **3.1** Self-hosted fonts** — Inter (400–800) + IBM Plex Mono (400/500/600) woff2 committed under `server/render/template/fonts/` + `@font-face` in the template CSS. Context: ARCH §4.1 — deterministic shaping, no CDN on the Pi. Acceptance: board renders with zero network fetches.
- [x] **3.2** `server/render/charts.py`** — SVG builder, **presentation attributes only**; sparkline `viewBox="0 0 444 55" preserveAspectRatio="none"` scaled to card box; 1D: dotted prev-close baseline (`stroke-dasharray="1 5"`) + solid fill to price; 7D/30D: y-range low→high, no baseline/fill; empty history ⇒ NO DATA label (FR-7). Acceptance: pytest geometry tests per period.
- [x] **3.3** Jinja2 board template** — mirror `ui_design/dashboard.html` 1:1 at 800×480; **metrics dict** for composition (named metrics on the 8 px grid; FR-23 re-composition path), strictly `#000`/`#fff`; stripe texture with expanded gradient stops; header: date | clock in `dashboardTimeZone` (`zoneinfo`) + derived label (`America/Los_Angeles` → "AMERICA / LOS ANGELES") | market readout (session-progress bar / "Xh:Ym until close" / MARKET CLOSED); counters "STOCKS · 30D", "TASKS · 5 OPEN"; server-computed clock per `clockFormat`; tasks: overdue inverts row, today inverts chip, unused slots stripe; render at most 4 stocks / 6 tasks (FR-3). Acceptance: `--no-display` PNG at exactly 800×480 visually matches the mockup.
- [x] **3.4** `server/render/renderer.py` + `bits.py`** — `Renderer` interface `render(html, width, height) -> bitmap`; WeasyPrint impl per ARCH §4.2 (in-memory PDF→pixmap at dpi=96 ⇒ 1:1 panel px; `@page{size:Wpx Hpx;margin:0}`); `bits.to_1bit` point threshold (FR-20); ~15 s hard timeout; invoked via `asyncio.to_thread`. Chromium one-shot stays as oracle/fallback behind the same interface. Acceptance: pytest — exact pixel dims; timeout path raises and caller keeps last image.
- [x] **3.5** `--no-display` mode** — display swap to PNG writer (ARCH §4.2); full pipeline runnable headless. Acceptance: `python -m server.main --no-display` produces a board PNG on a dev box with StaticProvider.
- [x] **3.6** Parity gate** — render `ui_design/dashboard.html` once in headless Chromium at 800×480 → commit baseline PNG (`server/render/baseline/`); `scripts/parity.py` diffs a production WeasyPrint render against it (1-bit bitmap diff, tolerance for AA). Fix the three known residual deltas from the spike: header right inset, task-title ellipsis (`display:-webkit-box` is invalid CSS → ordinary rewrite), 4th stock card row clip. Acceptance: parity script green in CI-able form; deltas closed.

## M4 — Display controller (A-1)

- [x] **4.1 `server/display/`** — `EPDDisplay` wrapping the vendor stack (PyPI `waveshare-epaper`, top-level module `epaper`; driver module per `config.json` `panel.model`, e.g. `epd7in5_V2`): init, buffer bitmap, full refresh, clear; guarded vendor import; `NoDisplay` (PNG writer) shared with `--no-display`. Acceptance: interface tests with a fake driver; vendor code path is the only import of `epaper`.
- [x] **4.2 Power-safe behavior (FR-21)** — clean shutdown (SIGTERM / systemd `ExecStop`) clears panel to white; crash/power loss keeps last image; no partial writes. Acceptance: SIGTERM during idle ⇒ clear called; render failure ⇒ no clear.

## M5 — Web service & scheduler (A-4)

- [x] **5.1 FastAPI app (`server/main.py`)** — routes per ARCH §5: `GET /api/dashboard`, `PUT /api/stocks`, `PUT /api/tasks`, `PUT /api/settings`, `POST /api/reprint` (202, async), `GET /api/market/search?q=`, `GET /board` (loopback HTML), static PWA mount (`frontend/dist`), `/openapi.json`; errors `{ "error": … }`; capacity enforced in editor only (server persists what's sent, board slices — FR-3/FR-10). Acceptance: pytest against TestClient — every route, error shape, atomic PUTs.
- [x] **5.2 Scheduler (`server/sched.py`)** — 60 s wall-clock-aligned tick (minute + 1 s phase, original's shape): `store.get_doc()` → `market.get_snapshot()` → `render.board_html` → `Renderer` → `bits.to_1bit` → `display.refresh`; reprint trigger from `POST /api/reprint`; render off the event loop (`asyncio.to_thread`); any failure logs + keeps last image (FR-21). Acceptance: pytest with fake clock/provider/display — tick cadence, alignment, trigger, failure isolation.
- [x] **5.3 Typed client codegen** — `openapi-typescript` + `openapi-fetch` artifacts committed (`frontend/src/api/schema.d.ts`, `client.ts`); `npm run gen:api`; drift check script (regenerate + diff) wired into CI. Acceptance: CI fails when artifacts drift (ARCH §5.1).

## M6 — Editor PWA (A-6) — governed by `docs/EDITOR_UI.md`

- [x] **6.1 Theme** — `frontend/src/styles/globals.css`: §1 token table (light `:root` + `.dark` overrides, extended state tokens), `@theme` radius/shadow/type/tracking scale, self-hosted Inter + Plex Mono. Guardrail: no arbitrary values anywhere. Acceptance: token file matches §1 hex-for-hex; dark = variable blocks only.
- [x] **6.2 shadcn primitives + CVA extensions** — add `button badge card input textarea command calendar alert toggle-group separator skeleton sonner label`; extend via CVA only: Button `destructive-soft` + sizes `icon-sm`(28)/`xl`(48); Badge `up`/`down`/`mono`; Alert `warning`. Acceptance: extensions live in variant tables, not ad-hoc classes (EDITOR_UI §2).
- [x] **6.3 Composites** — §4 inventory: `AppScreen`, `IconButton`, `SectionHeader`, `RowShell`, `StockCard`, `TaskRow`, `ChangeChip`, `DuePill`, `CapacityWarning`, `TickerSearch`/`SearchResultRow`, `SegmentedControl` (track|chips), `SettingsCard`/`SettingsRow`, `Sparkline`, `Toaster`+`toast()`. Acceptance: each mock class in EDITOR_UI §3 maps to a component; second-occurrence rule respected.
- [x] **6.4 Data layer** — typed client hooks: `useDashboard` (boot), `useTickerSearch` (debounced), `useReprint`; list-replace PUTs optimistic, failed saves toast never drop (ARCH §5.1); unreachable-Pi error/retry state (NFR-3). Acceptance: no `fetch` outside the typed client.
- [x] **6.5 Screens + routing** — Edit (dnd-kit reorder → PUT, dimmed overflow, tap-to-edit), Settings (two `SegmentedControl`s saved on change + Push block button), Add/Edit stock and Add/Edit task as one component each, pre-populated in edit mode (`/stock/new`, `/stock/:symbol`, `/task/new`, `/task/:id`); dark mode via `next-themes` (system + explicit, FR-14). Acceptance: all four screens light+dark screenshot-reviewed against mocks.
- [x] **6.6 PWA shell** — manifest, standalone display, icons (FR-8); no service worker (NFR-3). Acceptance: installable on iPhone-class device.

## M7 — Deploy & on-device validation (FR-22, NFR-6)

- [x] **7.1 `systemd/dashboard.service`** — `Restart=on-failure`, `WantedBy=multi-user.target`, venv python, `ExecStop` → clear panel to white (FR-21). Acceptance: unit parses; start-at-boot + crash restart verified on Pi.
- [x] **7.2 `scripts/deploy.sh`** — build frontend on dev box (`npm ci && npm run build`), rsync repo + `dist/`, pip install (`requirements-pi.txt`), `systemctl restart`. No Node on the Pi. Acceptance: scripted, recoverable deploy (NFR-6).
- [x] **7.3 Host-prep doc** — `docs/DEPLOY.md` (or README section): `raspi-config` SPI/GPIO, apt pango/cairo for WeasyPrint, pip `requirements-pi.txt`, committed fonts (no font packages). Chromium **not** required on Pi. Acceptance: a fresh Pi 3 OS image reaches a running dashboard following the doc.
- [ ] **7.4 On-Pi acceptance checklist** — real panel refreshes at 800×480; 60 s cadence holds with render in the loop; RSS headroom (web idle + render transient); SD writes only on edits (spot-check); clean shutdown clears; phone PWA installs, edits save, Push reprints; market freeze after close. Acceptance: every line checked on hardware.

## M8 — CI & doc sync

- [x] **8.1 CI workflow** — `scripts/check.sh` (ruff format `--check` + ruff check + mypy `--strict`, NFR-8 gate), pytest (server), `npm run lint && format:check && typecheck && build` (frontend), codegen drift check, parity diff (WeasyPrint render vs committed baseline; Chromium oracle available on runner or design-time). Acceptance: green pipeline; drift/regression fails it.
- [x] **8.2 Living docs** — TODO items checked here as they land; if implementation changes a settled decision, update PRD/ARCH/EDITOR_UI/`ui_design/` together first (AGENTS sync agreement). Acceptance: no stale doc descriptions at any commit.