# AGENTS.md

Guidance for AI coding agents working in this repository.

## What this project is

`initialxy-dashboard-neo` is a spiritual successor of
[`initialxy-dashboard`](https://github.com/initialxy/initialxy-dashboard): time, stocks and
tasks on an always-on **800×480 1-bit e-ink display** (Waveshare 7.5″) driven by a
**Raspberry Pi 3**, configured from an **iPhone-class phone** over the LAN.

**Current phase: code quality & engineering excellence.** The product is built and shipping
(M0–M8 + polish phases landed); the active plan is `TODO.md` (phase Q1–Q7: unification,
modularization, test tightening, guardrails — all behavior-preserving). Governing docs:
`docs/PRD.md` (requirements), `docs/ARCH_DESIGN.md` (technical design), `docs/EDITOR_UI.md`
(editor architecture); `ui_design/` remains the settled look-&-feel reference.

## Repository map

| Path | What |
|---|---|
| `TODO.md` | **Start here for implementation** — checkable execution plan (M0–M8) with per-item context and acceptance bars. |
| `docs/PRD.md` | **Start here.** Requirements: purpose, FR-1…23, NFR-1…8, component requirements A-1…A-6, open questions Q1…Q4 (Q1–Q3 resolved in `docs/ARCH_DESIGN.md`). |
| `docs/DEPLOY.md` | Pi deployment: host prep, `scripts/deploy.sh`, systemd service, smoke test. |
| `docs/ON_PI_CHECKLIST.md` | **7.4 acceptance** — every line must be checked on real hardware. |
| `docs/EDITOR_UI.md` | Editor PWA component architecture: mock→shadcn theme token mapping, adopted primitives, composite-component inventory, guardrails. |
| `docs/ARCH_DESIGN.md` | Technical design draft: stack choices (one FastAPI process, React 19 + shadcn editor PWA, Jinja zero-JS board page, WeasyPrint renderer with Chromium as baseline oracle, SQLite, yfinance behind a provider protocol), component map A-1…A-6, render pipeline, API/storage schemas. |
| `ui_design/index.html` | Look-&-feel hub: constraints, e-ink design rules, mockups (live iframes), design-token specs (dashboard §03, editor §04), design decisions. **Source of truth for look & feel only — not a code base.** |
| `ui_design/dashboard.html` | Dashboard mockup — exact 800×480, strictly `#000`/`#fff`, self-contained. |
| `ui_design/editor.html` · `editor-dark.html` | Editor mockups, light + dark. Four phone screens each; share the same component CSS, dark only overrides `:root`. |
| `ui_design/README.md` | Proposal summary. |
| `systemd/dashboard.service` | Pi service unit (restart-on-failure; SIGTERM clears the panel, FR-21). |
| `.github/workflows/ci.yml` | CI: Python gates, pytest, parity, contract drift, frontend gates. |

## Hard constraints (non-negotiable)

- **Display**: pure 1-bit — only `#000` and `#fff`; the controller dithers anything in
  between. The current target is **800×480** and must be guaranteed to work, but the
  resolution is **configuration, not a code constant** — the owner may swap e-ink panels, so
  the dashboard is built against a configurable target (PRD FR-23).
- **Refresh**: one full-screen repaint per 60 s. No animation, no hover, no scroll. The board
  is a single static composition that reprints itself.
- **Compute**: Raspberry Pi 3 (quad-core A53, ~1 GB RAM), headless, micro SD storage
  (minimize writes). The original dashboard runs fine on this box — the workload is proven
  feasible, but neo must leave real headroom.
- **Display control**: the **one fixed tech component** — a Python layer driving the e-paper
  over GPIO/SPI with the vendor's own driver (`waveshare-epaper`). Everything else is free to
  choose.
- **Network**: home LAN only. The Pi serves the editor PWA; the owner's phone is the only
  client. No accounts, no cloud.
- **Editor runtime**: modern iPhone-class device — full color, radius, shadow, motion and
  inputs are all allowed. The old app's "edit mode in a corner" pattern is dead.
- **Type safety at maximum strictness** (PRD NFR-8): Python code is 100 % type-annotated
  and passes `mypy --strict` (plus `ruff`) with zero unexplained suppressions; TypeScript
  runs `strict: true` + `noUncheckedIndexedAccess`/`exactOptionalPropertyTypes` with no
  `any` and no unchecked casts; every Python↔TypeScript boundary goes through the typed
  OpenAPI-generated contract (pydantic → openapi-typescript/openapi-fetch, ARCH_DESIGN §5.1)
  — never hand-duplicated types. Static checks are merge gates, not advisory.
- **Format, lint, typecheck at commit time** (NFR-8): ruff (format + lint) for Python;
  Prettier + ESLint for TypeScript. Enable the hook once per clone with
  `scripts/install-hooks.sh` (versioned `.githooks/pre-commit` via `core.hooksPath`) — it
  auto-formats and auto-fixes staged files, then typechecks (mypy `--strict`,
  `tsc --noEmit`). Never commit with `--no-verify` to skip it.

## Product shape (see `docs/PRD.md` for the full requirements)

**Two independent frontends** — the defining architectural decision vs. the original's
shared SPA:

1. **Board page** — lean static HTML/CSS, **no JavaScript at render time**, minimal DOM, no
   frameworks. The rendering browser is a *printer*, not a layout engine. Must render
   `ui_design/dashboard.html` exactly at 800×480 (the guaranteed target; other panel
   resolutions are a flexibility goal — PRD FR-23).
2. **Editor PWA** — installable, four screens (edit · settings · add/edit stock · add/edit
   task), light + dark mode. Every edit — content and settings alike — saves immediately;
   **Push to Dashboard** only forces an immediate reprint; there is **no on-phone
   preview** of the board.

**The board**: header band (date | clock | market readout with session-progress
bar), stocks left, tasks right. Hard capacity **4 stocks / 6 tasks** — the board can't
scroll. Tasks have **no done state**; a finished task is simply removed.

**Data**: a swappable market-data provider (the original's yfinance capability is the bar)
for prices, previous close and chart history; fetched on a minimum-interval cadence and
frozen when the market is closed. Editor stock search needs a symbol → (name, exchange)
lookup only.

**Architecture components** (requirements, not implementation — PRD §7):
- **A-1 Display controller** (Python, fixed) — owns the e-paper; everything talks to it,
  never to the hardware.
- **A-2 Board renderer** — (data, settings) → 1-bit image at the configured panel
  resolution (guaranteed target: 800×480). Q2 resolved: WeasyPrint is the production
  renderer (spike-validated against the mockup); headless Chromium is the baseline oracle
  and fallback. Any engine must honor the exact visual spec.
- **A-3 Market data service** — fetch + cache, exposes current data.
- **A-4 Web service (LAN)** — serves the PWA, receives pushes, schedules reprints.
- **A-5 Storage** — persistent, bounded-write, single-writer; pushes are atomic.
- **A-6 Editor PWA** — talks only to A-4.

Steady state: `schedule → A-3 → A-2 → A-1` every 60 s. Edit: `phone → A-4 → A-5 (atomic)`;
the board picks it up on the next 60 s cycle, or immediately on a Push trigger.

**Visual design**: all appearance decisions (e-ink rules, dashboard layout, editor screens,
design tokens) live in `ui_design/index.html` and the mockups. Do not re-litigate settled
look decisions; if a requirement forces a visual change, update mockups + `index.html` +
`docs/PRD.md` together.

## Open questions (PRD §8)

- **Q1 Push protocol** — resolved: plain JSON HTTP; edits save immediately, "Push" is only a
  reprint trigger.
- **Q2 Board renderer** — resolved: WeasyPrint primary, headless Chromium as baseline
  oracle/fallback.
- **Q3 Data provider** — resolved: yfinance behind a `MarketProvider` protocol.

(Former **Q4 chart periods** is resolved: periods are **1D / 5D / 1M**, aligned with
Yahoo's quote page. 5D/1M drop the chart baseline and fill — the chart spans its low to
high — but the change % is Yahoo's `chartPreviousClose` semantics: vs the close of the
session immediately before the window opens (verified against Yahoo's chart API meta),
not vs the window's first point; see FR-1/FR-15.)
- **Q4 Chart periods** — what data does A-3 cache for 5D/1M?

## Working agreements learned the hard way

- **Always read the user's annotated screenshots first** and interpret the annotations
  before touching code.
- **Spacing feedback is about perceived ink-to-ink gaps, not box gaps.** Measure with pixels
  (render in headless Chrome at 1×, then scan ink rows with Python/PIL) and tune padding
  until the visible gaps are equal — then re-measure to verify. The board's rhythm is an
  8 px ink gap.
- The dashboard stage must render at **exactly 800×480** (1:1 pixel mapping — the guaranteed
  target; the layout must stay re-composable for other 1-bit resolutions, PRD FR-23). Verify
  row/col budgets add up to the integers.
- **Don't name the original's binary RPC framework in this project's documentation.** The
  successor moves past it, not in its shadow — if you must mention it, say "the original's
  binary RPC layer" or "the original's stack."
- **The design proposal is look & feel only.** `ui_design/` is the visual reference, never a
  source of code: implementers re-express its tokens (editor: Tailwind + shadcn theme
  variables; board: Jinja/CSS matching the spec) and do not copy mockup markup or CSS.
- **Keep the documents in sync**: mockups, `ui_design/index.html` and `docs/PRD.md` describe
  the same product from three angles (look, narrative, requirements). Stale descriptions are
  a recurring defect — if one changes, check the other two.
- Requirements live in `docs/PRD.md`; technical design lives in `docs/ARCH_DESIGN.md`. Keep
  the two in sync — if a design decision contradicts a requirement, update the PRD first,
  then the design.
