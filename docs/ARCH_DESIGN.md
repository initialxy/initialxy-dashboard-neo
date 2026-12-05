# ARCH_DESIGN — initialxy-dashboard-neo

**Status:** Proposal — supersedes open questions Q1–Q3 of [`PRD.md`](PRD.md).
**Requirements:** [`PRD.md`](PRD.md) is the contract; this doc proposes how to meet it.
**Visual spec:** [`ui_design/`](../ui_design/index.html) is the source of truth for look & feel.

---

## 0. Decisions at a glance

| Decision | Choice | Rejected |
|---|---|---|
| Editor PWA | **React 19 + Vite + shadcn/ui (Tailwind v4)** — a static SPA, built off-device, served as static files; no Node on the Pi | Next.js: server runtime and framework conventions are dead weight on a LAN appliance (static export still carries the extra runtime); Vue 3: the original's stack, but the ecosystem the editor wants (shadcn) is React-first; no-build vanilla: the editor has search/drag/calendar/state |
| Board page | **Server-rendered Jinja2 HTML, zero JS** at render time; self-hosted fonts; server-computed clock/market readout | Client-side JS board (violates FR-5); static file (data must be embedded per render) |
| Board renderer (Q2) | **WeasyPrint** — HTML→PDF→PNG in-process, spike-validated against the mockup; chart SVGs carry presentation attributes; **Chromium one-shot demoted to baseline oracle + fallback**; behind a `Renderer` interface | Chromium one-shot as primary (transient ~300 MB spike per render on a Pi 3); persistent CDP (resident RAM); Selenium (original, heaviest); wkhtmltoimage (dead WebKit); PIL-native (drops the HTML board, needs a PRD amendment) |
| API & type contract | **Plain JSON over HTTP**; pydantic → OpenAPI → `openapi-typescript` + `openapi-fetch`; generated client artifacts committed, CI fails on drift | The original's binary RPC layer (bespoke runtime, no type-safety tooling); gRPC/GraphQL (ceremony for one client); WebSockets/SSE (no server→phone push) |
| Storage | **SQLite** (`data/dashboard.db`) — row-level CRUD, one transaction per edit, WAL + `synchronous=NORMAL`, `PRAGMA user_version` migrations; the logical document (NFR-7) survives as the contract materialized by `store.get_doc()` | Whole-document JSON file (rewrites, no row-level writes); ORM/framework (unneeded) |
| Market data | **yfinance behind a `MarketProvider` protocol**; `StaticProvider` for dev/CI; fetch discipline + freeze per FR-17 | Hard-wired yfinance (no testability, no swap path) |
| Config | Two tiers: `config.json` (config-file tier) + settings rows in the store (editor tier), per FR-16 | Single config file (editor can't reach it); env vars only |
| Process & supervision | **One Python asyncio process** (FastAPI + uvicorn) hosting web service, scheduler, market service, render trigger; systemd for restart + boot | Multi-process (more moving parts on a Pi 3); cron (crude, no supervision story) |
| Static checking (NFR-8) | **Python:** mypy `--strict` + ruff, fully annotated, zero suppressions without inline justification; **TypeScript:** `strict: true` + `noUncheckedIndexedAccess`/`exactOptionalPropertyTypes`, no `any`; **boundary:** pydantic → OpenAPI → generated TS types (see API row); all checks are CI merge gates | Runtime-only Python; `strict`-less TS configs; hand-written duplicate types at the boundary |
| Formatting, lint & commit hook | **Ruff** does Python format + lint (one tool, replaces black/isort/flake8); **Prettier** (format) + **ESLint** flat config (lint) for TypeScript; versioned `.githooks/pre-commit` wired via `scripts/install-hooks.sh` (`core.hooksPath`) — auto-formats and `--fix`-lints staged files, then typechecks (mypy `--strict`, `tsc --noEmit`) | husky/lint-staged (Node tooling owning git config); style-by-review (drift, wasted review cycles); hook only in CI (local commits land unformatted) |

---

## 1. Why this shape

The original proves the workload on a Pi 3, but its shape carries costs neo should not
inherit: a resident Chromium session driven through Selenium every 60 s, and one SPA
playing two incompatible roles. Neo keeps the proven *workload* (fetch → compose → ink,
every 60 s) and sheds the heavy *machinery* around it.

### 1.1 Headroom on a Pi 3 (NFR-1)

The original's render cost is `selenium → chromedriver → Chromium session → screenshot`,
every 60 s. Neo removes the browser from the steady-state loop entirely:

- **WeasyPrint renders in-process** — spike-measured on the dev box: full board in **1.19 s,
  109 MB peak RSS**. HTML string in, PDF out, PyMuPDF rasterizes to the panel bitmap; no
  browser launch, nothing on disk.
- **The board page is zero-JS** (FR-5): static HTML/CSS with embedded data, no fetches, no
  framework bundle — the engine is a print step, not a layout engine.
- **Steady-state idle** is just the FastAPI process (~60–100 MB) plus pandas when data is
  warm; the render is a ~1–2 s transient.
- Budget check: render + e-paper full refresh (~2–4 s) per minute leaves ~55 s idle.
  Comfortable, with the Chromium-era headroom problem gone.

**Q2 escape hatch:** the render step sits behind a `Renderer` interface (`render(html,
width, height) -> bitmap`). Chromium one-shot stays in the repo as the **baseline oracle**
and documented fallback; persistent-CDP remains an option behind the same interface. The
interface is the commitment; the engine is an implementation detail (A-2 allows this).

### 1.2 Fidelity (the acceptance bar)

**The spike validated WeasyPrint against the actual mockup** — full board at 800×480 in
1.19 s / 109 MB peak RSS, zero warnings after two mechanical fixes: (1) chart SVGs carry
**presentation attributes** (`fill=`, `stroke=`, `stroke-dasharray=`) instead of CSS-class
styling, because WeasyPrint ignores SVG properties as CSS; (2) the empty-slot texture was then
a CSS gradient stripe using the expanded gradient-stop syntax (`#000 0, #000 4px, #fff 4px,
#fff 8px`) — it is now an SVG data-URI tile (owner-supplied geometry). Both are choices we
control server-side: production SVGs are generated with attributes, production CSS is written
for the engine. Residual deltas — header right inset, task-title ellipsis, a 4th-card row
clip — are ordinary CSS fixes.

**Parity gate:** Chromium — the engine the working agreement measures ink gaps in at 1× —
stays as the oracle. The mockup is rendered once in headless Chromium at 800×480 and that
PNG is committed as the baseline; every production WeasyPrint render is diffed against it.

**The mockups are look-&-feel only — not a code base.** `ui_design/` is the visual reference
for both frontends; neither one copies markup or CSS from it. The editor re-expresses the
tokens (design tokens §04 → Tailwind + shadcn CSS-variable theme, light/dark via the class
strategy); the board page is built as Jinja/CSS that matches the visual spec 1:1. shadcn/ui
copies components into the repo (Radix primitives + Tailwind classes) rather than pulling a
component package — no upstream churn on the appliance — and its Calendar (react-day-picker),
Dialog, Switch and segmented controls map straight onto the Add Task and Settings screens.

### 1.3 The write path: SQLite

Single user, single writer, home LAN — but the editor's operations are real CRUD (add,
edit, delete, per-item reorder), and SQLite is the right tool for row-level writes: one
transaction per edit, no whole-document rewrites, crash-safe by construction (FR-13). The
logical "dashboard document" (NFR-7) survives as the contract the store materializes — the
pydantic models and the OpenAPI schema define its shape; SQLite is only the physical store.
Write frequency is per user edit only — market snapshots and search results live in memory,
not on disk — so SD wear stays bounded (NFR-2). Edits persist the moment they are made (FR-11); the board
picks them up on the next 60 s tick or immediately on a reprint trigger.

---

## 2. Component map (PRD §7) and repo layout

| PRD | Implementation |
|---|---|
| A-1 Display controller | `server/display/` — `waveshare-epaper` vendor driver; panel model/resolution from `config.json`; `NoDisplay` impl for dev |
| A-2 Board renderer | `server/render/` — Jinja2 board template, attribute-styled SVG chart builder, WeasyPrint `Renderer` (production), separate `chromium.py` baseline oracle (design-time only), greyscale panel bitmaps |
| A-3 Market data service | `server/market/` — `MarketProvider` protocol, `YFinanceProvider`, `StaticProvider`; fetch discipline + freeze per FR-17; `MarketSession` owns all session math (shared with the board header); in-memory snapshot + search caches (no SD writes) |
| A-4 Web service | `server/app.py` — FastAPI routes (PWA statics, `/board`, JSON API); `server/main.py` — composition root: uvicorn, scheduler loop, reprint trigger, `--once` |
| A-5 Storage | `server/store.py` — stdlib `sqlite3`, pydantic models at the boundary; one transaction per edit |
| A-6 Editor PWA | `frontend/` — React 19 + Vite + shadcn/ui; talks only to A-4; component architecture plan: [`EDITOR_UI.md`](EDITOR_UI.md) |

```
initialxy-dashboard-neo/
  server/
    app.py           # FastAPI routes + error shapes + SPA fallback
    controller.py    # BoardController: doc → snapshots → board HTML (the one data path,
                     #   shared by /board, /api/quotes and the scheduler pipeline)
    clock.py         # the one clock seam: every time-dependent component receives a Clock
    main.py          # composition root: build services, --once, uvicorn, signals, teardown
    sched.py         # startup print + 60 s wall-clock-aligned tick (minute + 1 s)
    config.py        # config.json load + validation
    store.py         # document models + atomic store
    market/          # A-3 (provider.py, service.py, session.py, yfinance_provider.py, static.py)
    render/          # A-2 (template/, charts.py, renderer.py, chromium.py, bits.py)
    display/         # A-1
  frontend/          # React 19 + Vite editor (built to frontend/dist, served by A-4)
  config.json        # config-file tier (FR-16)
  data/              # runtime: dashboard.db (gitignored)
  scripts/           # deploy.sh, install-hooks.sh, check.sh, check_contract.sh, gen_api.sh,
                     #   parity.py / gen_baseline.py / parity_fixture.py / dump_openapi.py
                     #   (Python ones run as `python -m scripts.*`, no sys.path hacks)
  systemd/           # dashboard.service
  .githooks/         # versioned git hooks (pre-commit: format+lint+typecheck); enable via scripts/install-hooks.sh
```

---

## 3. Data flows

**Steady state (one print at startup, then every 60 s, 1 s past each minute):**

```
sched tick → BoardController.board_html()              # doc → snapshots → HTML; the same
          → Renderer.ink(board_html, 800, 480)          #   path serves /board and /api/quotes
          → bits.to_1bit(img) → display.refresh(img)   # last image kept on any failure (FR-21)
```

Market snapshots come from `MarketService`, frozen when the market is closed
(`MarketSession.state().polling`); the board header's readout is the same
session model, so fetch discipline and display can't drift.

**Edit:** `phone → PUT /api/... → store (SQLite transaction)`; board sees it on the next tick.

**Push:** `phone → POST /api/reprint → render+ink immediately`. Saves nothing (FR-11).

The engine receives the HTML **string** with `base_url` at the repo root, so self-hosted
fonts load from disk in-process; `/board` stays served over loopback HTTP for LAN debugging
and for the Chromium oracle, which needs a URL.

---

## 4. Render pipeline details

### 4.1 Board page (zero JS, deterministic)

- Jinja2 template mirroring `../ui_design/dashboard.html` 1:1 at 800×480; other resolutions are
  a re-composition from the same named metrics (FR-23) — the template reads panel size and
  chart geometry from a metrics dict, not magic numbers.
- **Server-side computation:** clock/date formatted in `dashboardTimeZone` via `zoneinfo`
  (a valid IANA ID); the date line follows `dateFormat` (strftime — the mockup's
  uppercase is CSS); no timezone or year line on the board (owner decision: unreadable at
  glance distance); market readout ("Xh Ym until close" / MARKET CLOSED) computed from session params; SVG
  chart polylines scaled to the card box with period semantics per FR-1/FR-15 (1D: prev-close
  dotted baseline (full width) + solid fill; 5D/1M: low→high range, no baseline). Mid-session
  the 1D chart's x-axis is compressed to the session-progress fraction — the newest point
  lands at progress × card width, inking only as far as the header bar (FR-1). Missing data
  → **NO
  DATA** label (FR-7).
- **Self-hosted fonts** (Inter + IBM Plex Mono woff2 committed to the repo, `@font-face`):
  deterministic shaping, no system-font drift on the Pi.
- Strict `#000`/`#fff` only (FR-2); the texture tile as a continuous body-level background
  with opaque content cover, as designed (owner-supplied, `ui_design/texture.svg`).

### 4.2 Render invocation (A-2)

```python
doc = HTML(string=board_html, base_url=REPO).render()   # WeasyPrint, in-process
pdf = doc.write_pdf()                                   # bytes, no disk
img = bits.to_1bit(pymupdf.open(stream=pdf, filetype="pdf")[0]
                   .get_pixmap(dpi=96))                # 96 dpi ⇒ exact panel px
```

- `@page { size: ${W}px ${H}px; margin: 0 }` + `dpi=96` maps 1:1 to the configured panel
  resolution (FR-23 reads W/H from `config.json`). WeasyPrint 70 has no `write_png`; the
  PDF→pixmap hop (`HTML(string=…).render() → write_pdf() → get_pixmap(dpi=96)`) is the
  supported path.
- `bits.to_bitmap` filters the supersampled render down to panel size and keeps it as
  anti-aliased greyscale — the vendor driver's `getbuffer()` does the final 1-bit conversion
  panel-side, which the owner found cleaner than a point threshold here (FR-20).
- Hard timeout (~15 s) guards the tick; any failure keeps the last image on the panel (FR-21).
- Render is CPU-bound → runs on a worker thread (`asyncio.to_thread`) so the LAN API stays
  responsive during the ~1 s render.
- Clean shutdown (systemd `ExecStop`, §8) clears the panel to white (FR-21); a crash or power
  loss keeps the last image.
- `--no-display` flag (as the original) swaps A-1 for a PNG writer: the pipeline runs headless
  for dev, CI and the parity diff.
- **Chromium oracle/fallback** (design-time and fallback only): the same board HTML rendered
  by headless Chromium one-shot (`--screenshot`, profile/cache on `/dev/shm`) produces and
  refreshes the committed baseline, or stands in if WeasyPrint ever regresses.

---

## 5. API (Q1 resolved: plain JSON over HTTP)

Single origin, single writer (the server). Editor calls:

| Method & path | Purpose |
|---|---|
| `GET /api/dashboard` | Full document (stocks, tasks, settings) for editor boot |
| `GET /api/quotes` | Editor stock rows (mock screen 1): `[{symbol, price, changePercent, history}]` at the settings chart period — same snapshot cache as the board tick, so no extra upstream fetch (FR-15) |
| `PUT /api/stocks` | Replace stock list (add/edit/delete/reorder in one atomic write) |
| `PUT /api/tasks` | Replace task list, same shape |
| `PUT /api/settings` | `{clockFormat, chartPeriod}` — saved on change (FR-9.2/FR-11) |
| `POST /api/reprint` | Force immediate render+ink (FR-11); 202, renders async |
| `GET /api/market/search?q=` | Ticker type-ahead → `{symbol, name, exchange}` (FR-18), proxied from the provider; results cached in memory (last 100, 12 h TTL) so type-ahead never thrashes upstream |
| `GET /board` | Board HTML (loopback; also handy for LAN debugging) |

List-replace (rather than per-item endpoints) matches the editor's mental model ("the list
as I see it"), keeps atomicity trivial, and makes single-session last-write-wins explicit
(FR-13). Capacity is enforced in the editor (FR-10), not the store: the server persists
what the user sends; the board slices to the first 4/6 (FR-3).

### 5.1 Conventions

- **Transport:** plain JSON over HTTP via `fetch`, same-origin — no CORS. No binary RPC
  layer (the original's choice), no gRPC, no GraphQL: request/response is the honest model.
  No WebSockets/SSE either — there is no server→phone push (no live preview, FR-11).
- **Typed contract (type safety is a requirement):** the pydantic models are the single
  source of truth; FastAPI emits OpenAPI at `/openapi.json`; the editor generates TypeScript
  types (`openapi-typescript`) *and* a typed fetch client (`openapi-fetch`), so requests are
  checked end-to-end at compile time against the server's schema — the guarantee a codegen'd
  RPC stub gives, minus a bespoke runtime. Generated artifacts are committed and CI fails if
  they drift from a fresh regeneration, so the client can never silently go stale; the
  server still validates every write at runtime via pydantic — the runtime half of the
  contract.
- **Errors:** non-2xx with a JSON `{ "error": … }` body; the editor toasts and surfaces a
  failed save — never drops one silently.
- **No auth:** single user on a home LAN (NFR-3); the document's `version` field is the
  only versioning.

---

## 6. Storage & config schemas (NFR-7)

`data/dashboard.db` — SQLite, single writer, one transaction per edit:

```sql
CREATE TABLE stocks   (ord INTEGER PRIMARY KEY, symbol TEXT NOT NULL);
CREATE TABLE tasks    (ord INTEGER PRIMARY KEY, title TEXT NOT NULL, due TEXT);
CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);  -- clockFormat, chartPeriod
```

Row order *is* the user order (FR-12); reorder is an `ord` update inside one transaction.
Tasks have no done state (FR-4). Market snapshots (`price`, `prevClose`, period history) and
type-ahead search results are **in-memory only** — last-good lives for the process lifetime
(a cold start shows NO DATA until the first successful fetch, FR-7), search is capped at the
last 100 results with a 12 h TTL. Nothing volatile touches the SD card (NFR-2).

The logical document (NFR-7) is what `store.get_doc()` materializes from those tables —
shape defined by the pydantic models, which double as the OpenAPI contract (§5). Schema
version lives in `PRAGMA user_version`; migrations are tiny keyed steps, not a framework.

`config.json` (config-file tier, FR-16):

```json
{
  "port": 8010,
  "dashboardTimeZone": "America/Los_Angeles",
  "dateFormat": "%a %b %d",
  "market": { "open": "09:30", "close": "16:00", "timeZone": "America/New_York" },
  "panel": { "model": "epd7in5_V2", "width": 800, "height": 480 }
}
```

`dateFormat` is a strftime pattern; `dashboardTimeZone` must be a valid IANA ID (validated
at config load).

---

## 7. SD-write budget (NFR-2)

| Source | Frequency | On SD? |
|---|---|---|
| Editor edits → `dashboard.db` | per user action | yes, SQLite transaction, KB-scale |
| Market fetch + search cache | ≥275 s while open (+5 min post-close grace); **zero once frozen** | **no** — in-memory |
| Render artifacts (PDF/bitmap) | every render | **no** — in-memory; tmpfs only if spilled |
| Logs | runtime | journald (optionally `Storage=volatile`) |
| Chromium oracle | design-time/CI only | profile+cache on tmpfs when it runs |

SQLite runs in WAL mode with `synchronous=NORMAL`: fewer fsyncs than a rollback journal —
gentler on SD — with bounded checkpoints.

---

## 8. Deploy & supervision (FR-22, NFR-6)

- `systemd/dashboard.service`: `Restart=on-failure`, `WantedBy=multi-user.target`, runs
  `server/main.py` venv python; `ExecStop` clears the panel to white (FR-21). Start-at-boot +
  crash restart for free.
- `scripts/deploy.sh`: sync repo, build frontend (`npm ci && npm run build` on the dev box,
  `dist/` rsynced — **no Node on the Pi**), pip install server deps, `systemctl restart`.
- Host prep documented once: enable SPI/GPIO (`raspi-config`), apt pango/cairo for
  WeasyPrint, pip `fastapi uvicorn pydantic yfinance weasyprint pymupdf waveshare-epaper`.
  Chromium is **not required on the Pi** — the oracle runs on the dev box/CI.
- Fonts committed in `server/render/template/fonts/` — no font packages needed on the Pi.

---

## 9. Resolved open questions

- **Q1 (push protocol):** settled — plain JSON HTTP; edits are `PUT`s, "Push to Dashboard"
  is `POST /api/reprint`, a render trigger on the same machine. No protocol ceremony.
- **Q2 (renderer):** settled — WeasyPrint as the production renderer, spike-validated
  against the mockup (1.19 s / 109 MB peak, zero warnings once SVGs carry presentation
  attributes and the stripe gradient uses expanded stops); Chromium one-shot demoted to
  baseline oracle + fallback behind the same `Renderer` interface.
- **Q3 (provider):** settled — keep yfinance, isolated behind `MarketProvider`; `StaticProvider`
  exists for dev/CI so the rest of the system is testable without network.

---

## 10. Risks & mitigations

| Risk | Mitigation |
|---|---|
| WeasyPrint silently ignoring a CSS feature | spike warnings + parity-gate diff catch it at build time; production CSS kept to the validated subset; engine pinned by the baseline diff |
| yfinance flaky/undocumented | Provider isolation + in-memory last-good cache + NO DATA (FR-7); StaticProvider for dev |
| Font/shape drift vs mockups | Self-hosted fonts; acceptance test = `--no-display` screenshot at 800×480 diffed against a committed baseline |
| Panel swap (FR-23) | Metrics dict + config-driven panel size; 800×480 remains the acceptance bar |
| SD wear | §7 budget; every volatile artifact on tmpfs |

## 11. Dev & test story

- **Static gates (NFR-8):** `mypy --strict` + `ruff check` on every Python change; `tsc
  --noEmit` with the strictest flags on every TS change; the OpenAPI→TypeScript codegen
  drift check (§5.1). No merge with a red gate; suppressions (`type: ignore`, `@ts-ignore`,
  `@ts-expect-error`) need an inline reason and are reviewed as exceptions.
- **Formatting & lint:** ruff (format + lint) for Python; Prettier + ESLint flat config for
  TypeScript. `.githooks/pre-commit` (enable once per clone with `scripts/install-hooks.sh`)
  auto-formats and auto-fixes staged files, re-stages them, then runs the full typecheck —
  failing the commit on any remaining lint/type error. Missing local tooling degrades to a
  warning (CI is the enforcement).
- `pytest`: store atomicity (temp SQLite file), market freeze discipline, chart SVG geometry per period,
  greyscale panel bitmaps, config validation.
- `--no-display` mode makes the full pipeline runnable anywhere; CI diffs the WeasyPrint
  render against the committed Chromium-rendered baseline at 800×480.
- Editor dev runs against a mocked API (Vite dev server proxy); no Pi needed.