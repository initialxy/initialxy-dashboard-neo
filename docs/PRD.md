# PRD — initialxy-dashboard-neo

**Status:** Requirements settled; technical design drafted in [`ARCH_DESIGN.md`](ARCH_DESIGN.md)
**Predecessor:** [`initialxy-dashboard`](https://github.com/initialxy/initialxy-dashboard)
**Frontend proposal:** [`../ui_design/`](../ui_design/index.html) (source of truth for look & feel)

---

## 1. Background

`initialxy-dashboard-neo` is the spiritual successor of `initialxy-dashboard`: an always-on
personal dashboard on a **Waveshare 7.5″ 1-bit e-ink display (800×480)**, driven by a
**Raspberry Pi 3**, showing **time, stocks and tasks**. The original is known to work on
exactly this hardware; the successor must serve the **same purpose** while freeing the
implementation from the original's tech stack (Tornado + Vue + yfinance and its binary RPC
layer are all replaceable). Only one component is unavoidable: a **Python layer that controls the e-paper
over GPIO/SPI using the vendor's own driver** (`waveshare-epaper`).

The original's architecture, for reference:

- A single Python process serves the web app, exposes a small REST API with binary RPC
  payloads, fetches market data via `yfinance`, persists to SQLite, and every 60 s takes a
  **Selenium screenshot of headless Chromium** rendering the *same* Vue bundle, then pushes
  the bitmap to the e-paper.
- One shared bundle plays both roles: view mode (greyscale dashboard) and edit mode (color,
  toggled by a corner button / `#e` hash).

Two problems this successor must solve:

1. **Render cost.** Headless Chromium on a Pi 3 is heavy (it works, but leaves little
   headroom). The neo dashboard page is designed to be maximally lean (static HTML/CSS, no
   JS at render time) so the browser acts as a printer, not a layout engine.
2. **Shared-bundle coupling.** Reusing the same SPA for the phone editor and the board
   render is not sustainable as the editor grows. Neo **splits them into two distinct
   frontends** with different runtimes and constraints.

## 2. Purpose & users

- **Single user** (the owner), one display, one Pi, one home network.
- The Pi is a headless appliance; all configuration happens from a **phone over the LAN**.
- The board is glanceable ambient information: read at a distance, once per 60 s refresh.

## 3. Goals / non-goals

### Goals

- **G1.** Reproduce all core value of the original: a live clock+date, a small set of stock
  quotes with intraday charts, and a short task list with due dates — on the same 800×480
  e-ink display, refreshed every 60 s.
- **G2.** Edit everything (content and settings) from a **PWA on a phone**, installable to
  the home screen, reachable over the LAN — no other device involved.
- **G3.** Run comfortably on a Pi 3 for months at a time, unattended.
- **G4.** Adopt the visual design already settled in `../ui_design/` (dashboard + editor,
  light & dark).

### Non-goals

- Multi-user, multi-board, or remote (WAN) access.
- Any interactivity on the display itself (no touch, no input on the Pi).
- Animation, scroll, partial refresh, 4-grey rendering.
- Historical dashboards, theming beyond the two editor modes, localization.

## 4. Environment (hardware constraints)

These are facts, not design choices — with one exception: the display **resolution is the
current target, not a permanent constraint** (see FR-23).

| Item | Constraint |
|---|---|
| Compute | Raspberry Pi 3 (quad-core A53, ~1 GB RAM), 64-bit Raspberry Pi OS, headless |
| Display | Waveshare 7.5″ e-ink — current target **800×480, 1-bit** (on/off; controller dithers in-betweens). The resolution is a **configuration datum, not a code constant**: the owner may swap in a different e-ink panel later, and the system must support that without code changes. 800×480 must be guaranteed to work. |
| Display control | **Python + vendor driver** (`waveshare-epaper`) over GPIO/SPI — the one fixed tech component |
| Network | Home LAN only; Pi serves the editor PWA; owner's phone is the client |
| Storage | Micro SD — writes should be minimized (card longevity is a real concern the original already mitigates) |
| Refresh model | **One full-screen bitmap per 60 s**; the board is a static composition that reprints itself |

## 5. Functional requirements

### 5.1 The board (dashboard)

Requirements below follow the settled design in `../ui_design/dashboard.html`; that file and
its token spec are normative for appearance.

- **FR-1. Composition.** Single full-screen static layout filling the panel exactly
  (currently 800×480):
  - **Header band** (inverted): date | clock rendered in the configured dashboard timezone
    (`dashboardTimeZone`, a config-file datum — FR-16; a valid IANA ID; no timezone label on
    the board — the owner reads one clock, in one zone, from one room) |
    market readout (session-progress bar +
    "Xh:Ym until market close"; collapses to a single **MARKET CLOSED** line when the
    session is over). The market readout is always present — there is no toggle for it.
  - **Section labels** carry live counters: STOCKS shows the current chart period
    (e.g., "1M"); TASKS shows the number of tasks — every task on the list is open
    (e.g., "5 OPEN").
  - **Left column: stocks.** Each card: symbol, current price, and a change (▲/▼). Previous
    close is a data datum (FR-15) and the 1D chart baseline — never a displayed value. The
    chart is scaled to full card height and its semantics depend on the chart
    period: **1D** draws the previous-close level as a dotted line (spanning the full card
    width, like the original's reference line) with the move-to-close filled solid; while
    the session is open the 1D line and fill are **drawn only as far as the session has
    progressed** — the newest point lands at the session-progress fraction of the card
    width, so at 50 % of the session the chart inks halfway from the left, stopping exactly
    where the header's progress bar stops (as in the original); when the market is closed
    the chart fills the whole card. **5D/1M** have no baseline or fill — the y-range spans
    the line's lowest to highest point — and the change shown is vs the close of the
    session immediately before the period window opens (Yahoo's `chartPreviousClose`
    semantics), not vs the window's first point.
  - **Right column: tasks.** Each row: title + boxed due-date chip. Overdue inverts the
    whole row; due today inverts just the chip.
  - **Order is purely manual** (FR-12): the board renders stocks and tasks in the user's
    editor order — no automatic sorting by urgency, due date or symbol.
- **FR-2. 1-bit rendering.** The dashboard page may use only `#000` and `#fff`: no grey,
  opacity, gradient, shadow or border-radius (all dither into noise; the exception is the
  intentional body texture tile shown wherever stock/task space is unused).
- **FR-3. Capacity.** Hard limits: **4 stocks / 6 tasks** — the board cannot scroll.
  The body carries the owner-supplied texture tile (`ui_design/texture.svg`; 50 px: 2 px
  corner squares + a centered 2×2 cluster of 4 px squares) as one continuous background
  field; content covers it opaquely and unused stock/task space shows it as filler. Items
  beyond either limit are never shown on
  the board: it renders at most the first 4 stocks / first 6 tasks in user order. Users may
  store more of either; the editor surfaces and warns about the overflow (FR-9, FR-10).
- **FR-4. Tasks have no done state.** A finished task is removed; nothing is checked off,
  struck through or archived.
- **FR-5. Static, zero-interaction page.** No animation, no hover, no scroll, no client-side
  layout intelligence. The page must render correctly from data embedded in the document or a
  single fetch, with a minimal DOM and no frameworks at render time. The rendering engine is
  used strictly as a bitmap printer (see A-2).
- **FR-6. Time.** Clock + date update with every 60 s reprint, phase-locked to the wall
  clock: each reprint lands 1 s past the minute change (the original used a 10 s offset to
  let its browser renderer settle; we render with WeasyPrint and need no such slack).
  Format is user-configurable (FR-16).
- **FR-7. Resilience.** Transient failures of market data or the network must never break the
  board. The board falls back to the last good data, and a stock whose data is unavailable
  renders a **NO DATA** label in place of its chart — never a blank or crashed page.

### 5.2 The editor (PWA)

- **FR-8. Access.** The Pi serves an installable **PWA** on the LAN (manifest, standalone
  display, icons). The editor runs only on modern mobile browsers (iPhone-class); full color,
  motion, shadows and native inputs are allowed — none of the e-ink constraints apply.
- **FR-9. Screens.** The editor has four screens (per `../ui_design/editor.html`, with dark mode
  per `../ui_design/editor-dark.html`):
  1. **Edit** — stock and task lists with drag-to-reorder, tap-to-edit (reusing the Add
     screens in edit mode), delete, and section headers counting against board capacity
     ("Stocks · 5 / 4"). Overflow cards are visually dimmed but remain editable; the close
     button stays live.
  2. **Settings** — exactly two controls: clock format (24 h / 12 h) and chart period
     (1D / 5D / 1M; default **1D**). A setting change is saved the moment it is made;
     the screen's **Push to Dashboard** button forces an immediate reprint (FR-11).
  3. **Add / edit stock** — live ticker search (name + exchange tag; identity only, no price
     data in results), "already on the list" indicator, amber capacity warning at 4/4.
  4. **Add / edit task** — title composer + due-date chips (No date / Today / Pick a date) +
     month calendar, and the same amber capacity warning at 6/6.
- **FR-10. Capacity visibility.** The board's hard limits (FR-3) are surfaced in the editor:
  per-section counters ("Stocks · 5 / 4", "Tasks · 7 / 6"), greyed-out overflow cards
  (beyond the 4th stock / 6th task — identical card chrome, muted content, still fully
  editable), and capacity warnings on both add screens. The board shows at most the first
  4 stocks / 6 tasks in user order.
- **FR-11. Immediate save, explicit reprint.** Every edit — content (add / edit / delete /
  reorder) and settings alike — persists server-side as it is made; nothing is staged. The
  **Push to Dashboard** action (screen 2) saves nothing: it only forces an immediate reprint
  on top of the regular 60 s cadence (FR-19). There is **no live on-phone preview** of the
  board. (Exact wire protocol: open question Q1.)
- **FR-12. Persistence & ordering.** All content and settings persist across Pi restarts and
  power cycles. User ordering of stocks/tasks is preserved.
- **FR-13. Concurrency.** Single-user, single-session is the supported case; at minimum, no
  persisted edit may ever leave the stored state half-written (atomic update of the dashboard
  document).
- **FR-14. Dark mode.** The editor honors light/dark (system or explicit preference) using
  the two-token-palette approach already specified in the design files.

### 5.3 Data & market logic

- **FR-15. Stock data.** For each of the (≤ 4) symbols the system maintains: current price,
  previous close, the selected chart period's price history (default: 1D intraday,
  5-minute granularity; 5D/1M per settings), and the card's change value — always vs
  `prev_close`, where prev_close is the previous session's close for 1D and the close of
  the session immediately before the window opens for 5D/1M (Yahoo's `chartPreviousClose`,
  so the card matches Yahoo's quoted 5D/1M change %). A market data provider
  with the same capability as the original (Yahoo Finance via `yfinance`) satisfies this;
  the provider is a swappable component, not a requirement.
- **FR-16. Settings surface.** Two tiers, with the editor's Settings screen (FR-9.2) as the
  exhaustive list of what the phone can change:
  - **Editor-editable:** clock format, chart period.
  - **Config-file only** (as in the original's `appconfig.json`, which is the floor for
    expressiveness): date format, dashboard timezone (`dashboardTimeZone`, pre-populated as
    `America/Los_Angeles` — the clock's timezone, FR-1), market session parameters (open
    09:30, close 16:00, market timezone `America/New_York`), e-ink model and panel
    resolution (FR-23).
- **FR-17. Fetch discipline.** Market data is fetched on a minimum-interval cadence
  (original: ≥ 275 s between updates while the session is open, ≥ 30 s between symbol-set
  refetches) and **frozen when the market is closed** — the board keeps showing the closing
  values. Closing is inclusive of a short post-close polling grace (5 minutes, the original's
  `close + 300 s` leeway) so one last poll catches the official closing print; after the grace
  the day is frozen. The session clock (weekdays, market timezone) also drives the header
  readout (FR-1).
- **FR-18. Ticker lookup.** The editor's search needs a symbol → (name, exchange) lookup,
  type-ahead responsive, without depending on price data.

### 5.4 Display pipeline

- **FR-19. Reprint cadence.** The full board is re-rendered and re-inked on a 60 s
  wall-clock schedule, and once at startup (a fresh boot must not leave the panel blank or
  stale until the first boundary — as in the original). An additional immediate reprint
  happens right after a successful push.
- **FR-20. 1-bit guarantee, panel-side conversion.** Whatever is put on the panel must still
  be 1-bit at the panel's native resolution — but the render pipeline delivers an
  anti-aliased **greyscale** image and the panel driver performs the final 1-bit conversion.
  The renderer must not hard-threshold: owner feedback is that handing the anti-aliased
  greyscale frame to the panel yields a cleaner, less zig-zagged image. The page still must
  be designed strictly `#000`/`#fff` (FR-2), so the driver's conversion needs no dither art.
- **FR-21. Power-safe behavior.** On unexpected loss of data or render failure the panel
  simply keeps its last image (e-ink retains). A clean shutdown clears the panel; no partial
  writes.
- **FR-22. Supervision.** The whole system (web service, data fetch, display pipeline) is a
  single long-running service supervised on the Pi (restart on crash, start at boot). The
  original's "one process, everything in it" shape is a reasonable starting point but not
  mandated.
- **FR-23. Resolution flexibility.** The dashboard must be implemented against a
  configurable target (width × height, 1-bit), not a hardcoded one:
  - **800×480 is the guaranteed target** — the fully-specified composition in
    `../ui_design/dashboard.html` must work exactly as designed. This is the acceptance bar.
  - The layout should be expressed as the design already does — named metrics on an 8 px
    grid — so a different 1-bit panel is a re-composition from the same tokens and content,
    not a rewrite.
  - Other 1-bit resolutions are a best-effort goal: they must render correct content and
    visual language, may not be pixel-identical to the 800×480 spec, and are not part of the
    acceptance criteria until one is actually deployed.

## 6. Non-functional requirements

- **NFR-1. Pi 3 headroom.** Steady-state resource use must leave real headroom on a Pi 3:
  the original proves the workload is feasible, but neo should not run the web service and
  the headless renderer as competing heavy processes with the SD card churning. (The
  rendering tech is a design decision — see A-2 and Q2, resolved in the design doc.)
- **NFR-2. SD-card longevity.** Bounded write amplification: no per-minute disk writes for
  volatile data; persistence only on user edits (FR-11) — never on the 60 s reprint cadence.
- **NFR-3. LAN-only, no account, no cloud.** All state lives on the Pi. The editor requires
  the Pi to be reachable — offline operation is **not** a requirement (no service worker; an
  unreachable Pi shows an error/retry state). The Pi requires internet for market data — a
  data outage degrades the board to last-good/NO DATA (FR-7); it does not break the editor or
  the display.
- **NFR-4. Deterministic rendering.** The board image for a given (data, settings, minute)
  must be pixel-stable. The 60 s re-ink is unconditional: the clock changes every minute, so
  the composition always carries new information — no diffing or skip logic is wanted.
- **NFR-5. Two independent frontends.** The board page and the editor PWA are separate
  artifacts with separate budgets: the board page is lean static HTML/CSS (ideally zero JS);
  the editor is a modern mobile web app. They share no runtime code requirement and only
  what is explicitly chosen (e.g., a schema).
- **NFR-6. Upgradability.** Deploying a new version of the system to the Pi should be a
  scripted, recoverable operation (the original's dev experience — `./build && ./run` — is the
  bar, not the spec).
- **NFR-7. Data model as contract.** Stocks, tasks and settings are a small, versionable
  document that is the single source of truth shared by the editor (write) and the board
  (read). The original's data structs (`Stock{symbol, ord}`, `Task{desc, ord, ts}`,
  `FrontEndConfig`) are the floor for expressiveness; format is a design decision, not a
  requirement.
- **NFR-8. Maximum-strictness type safety & static checking.** Type safety and static code
  safety are upheld at the highest strictness both checkers offer, on every language in the
  repo: **Python** — 100 % type annotations, checked by a strict-mode type checker with no
  suppressions (`Any`/`ignore`/`type: ignore` require an inline justification, never a blanket
  config switch); **TypeScript** — `strict: true` plus the extra strictness flags, no `any`,
  no unchecked casts; and **their communications** — every Python↔TypeScript boundary
  (API requests/responses, the dashboard document) is derived from one typed source of truth
  and verified end-to-end at compile time, with CI failing on drift. Static checks are a
  merge gate, not advisory.

## 7. High-level architecture (component requirements, not implementation)

The following components must exist; how they are packaged is a technical-design decision.

- **A-1. Display controller (Python, fixed).** Owns the e-paper via the vendor
  driver: init, buffer from bitmap, full refresh, close/clear. Everything else talks to it,
  never to the hardware.
- **A-2. Board renderer.** Produces a greyscale (anti-aliased) image of the dashboard
  composition at the configured panel resolution from (data, settings); the panel driver does
  the final 1-bit conversion (FR-20). *Constraint:* it must honor the exact
  CSS/visual spec in `../ui_design/dashboard.html`, and the board page (FR-5) must be lean
  enough that rendering is not a CPU/memory problem on the Pi 3. The engine choice is a
  design decision — Q2 resolved in the design doc.
- **A-3. Market data service.** Fetches and caches quotes/history per FR-17, exposes current
  (data, settings) to A-2 and to the editor.
- **A-4. Web service (LAN).** Serves the editor PWA, receives the phone's edits and reprint
  triggers (FR-11), serves/accepts reads of the dashboard document, and triggers A-2→A-1 on
  schedule (FR-19).
- **A-5. Storage.** Persistent, bounded-write, single-writer store for the dashboard
  document (content + settings).
- **A-6. Editor PWA.** The four screens of FR-9; talks only to A-4.

Data flow (steady state): `A-4 schedule → A-3 (cached data) → A-2 render → A-1 ink`,
repeating every 60 s. Data flow (edit): `phone PWA → A-4 → A-5 (atomic save)`; the board picks
it up on the next 60 s cycle, or immediately when a Push trigger fires `A-2 → A-1`.

## 8. Open questions

| # | Question | Notes |
|---|---|---|
| **Q1** | **Push protocol** — how content+settings travel phone → Pi (plain HTTP endpoint? something else?)? | Semantics are settled (FR-11: every edit saves immediately; "Push" is only a reprint trigger); the wire format is the last loose piece. Carried over from `../ui_design` §05. |
| **Q2** | **Board renderer** — keep headless Chromium (proven, flexible, heavy) or a lighter engine? | Must render the exact `../ui_design/dashboard.html` spec at exactly 800×480. Decision at technical-design time; the board page's zero-JS design makes both viable. |
| Q3 | Data provider — stay with Yahoo Finance, or abstract now (e.g., allow a static/fake source for dev)? | Leans toward "keep yfinance, isolate behind the A-3 interface." |

Q1–Q3 are resolved in [`ARCH_DESIGN.md`](ARCH_DESIGN.md) §9 (design draft); the table is
kept for traceability.

## 9. Definition of done (for the requirements phase)

- [x] Push protocol (Q1) decided → recorded in the design doc.
- [x] Renderer choice (Q2) decided → recorded in the design doc.
- [x] Dashboard document schema (NFR-7) drafted.
- [x] Technical design (components A-1…A-6, processes, packaging) written and linked from this PRD.
