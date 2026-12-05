# TODO — execution plan

**Status:** Milestones M0–M8 (repo foundation → contracts → market data → renderer → display →
web service → editor PWA → deploy/CI) have all landed except **7.4 on-Pi acceptance** (open,
tracked below). This file now carries the next phase: board texture rework + editor motion pass.
**How to use:** check items off as they land; each item carries file paths and an acceptance bar.
If an item changes a settled decision, update the governing doc **first** (sync agreement in
[`AGENTS.md`](AGENTS.md)), then the code.

## Context map — which doc governs what

| Doc | Governs |
|---|---|
| [`docs/PRD.md`](docs/PRD.md) | Requirements: FR-1…23, NFR-1…8, components A-1…A-6. The contract. |
| [`docs/ARCH_DESIGN.md`](docs/ARCH_DESIGN.md) | Technical design: stack, component map, render pipeline, API, storage. |
| [`docs/EDITOR_UI.md`](docs/EDITOR_UI.md) | Editor PWA component architecture: tokens, primitives, composites, guardrails. |
| [`ui_design/`](ui_design/index.html) | Look & feel **only** — dashboard mockup + token spec §03, editor mockups + §04. Never a code base. |
| [`AGENTS.md`](AGENTS.md) | Hard constraints, working agreements, sync rules. |

## Completed history

M0–M8 all landed (see `git log`): Python/frontend scaffolds and strict static gates, SQLite
store, `MarketProvider` (yfinance), WeasyPrint renderer + charts + Jinja board template +
parity gate, vendor display driver with power-safe shutdown, FastAPI app + 60 s phase-locked
scheduler + typed client codegen, full editor PWA (four screens, light/dark, PWA shell),
systemd unit + deploy script + CI workflow. Context worth keeping:

- Panel: Waveshare 7.5″, **800×480 guaranteed**, 1-bit; resolution is config, FR-23.
- Capacity **4 stocks / 6 tasks**; full reprint every **60 s** (phase-locked), Push = reprint only.
- Render: WeasyPrint → PDF → pixmap at dpi=96 → exact panel px; failures keep the last image.
- Charts: SVG **presentation attributes only**. Storage: SQLite WAL, one transaction per PUT.
- API: plain JSON same-origin; list-replace `PUT`s; errors `{ "error": … }`. Port 8010.
- Python **3.13**; frontend React 19 + Vite + Tailwind v4 + shadcn/ui.

## N1 — Board texture: diagonal stripes → dot grid

Source: `~/texture.svg` — a 50×50 px tile (13.23 mm @ 96 dpi): a **4 px square dot at the
tile center (23,23)** plus **2 px squares at the four corners (0,0 / 48,0 / 0,48 / 48,48)**,
which tile into a regular dot grid. Replaces the 45° stripe fill of unused task slots.
SVG-data-URI backgrounds are confirmed to render identically in Chromium **and**
WeasyPrint (spike-tested pixel-exact), so mock and template can share the exact texture.

- [x] **1.1 Spike** — WeasyPrint renders the dot-grid SVG data-URI background pixel-exact.
- [x] **1.2 Mockup + template** — swap `.task.empty` / `.empties` stripe fills for the dot
  texture in `ui_design/dashboard.html` and `server/render/template/board.html.j2`; drop the
  `--stripe-*` vars and `BoardMetrics.stripe_ink/stripe_paper` (`server/render/board.py`).
  Acceptance: mock and production render the same texture; `scripts/check.sh` green.
- [x] **1.3 Spec sync** — update the stripe references in `ui_design/index.html` §03
  (design rules, dashboard narrative, token swatches) to describe the dot grid.
- [x] **1.4 Baseline + parity** — regenerate `server/render/baseline/dashboard.png`
  (`scripts/gen_baseline.py`) and get `scripts/parity.py` green against the new mockup.

## N2 — Optimistic settings saves

- [x] **2.1** `frontend/src/hooks/use-dashboard.tsx` — make `saveSettings` optimistic like
  `saveStocks`/`saveTasks`: update `doc` immediately, PUT in background, roll back + toast on
  failure. The Settings segmented controls currently freeze until the round-trip completes.
  Acceptance: toggling a segmented control reflects instantly; a failed PUT reverts + toasts.

## N3 — Editor motion pass (iOS feel)

Motion language: `cubic-bezier(0.32, 0.72, 0, 1)` (the iOS curve) exposed as an `ease-ios`
theme token; every animation honors `prefers-reduced-motion`.

- [x] **3.1 Screen transitions** — push/pop stack (`components/screen-stack.tsx`): forward
  navigation slides the new screen in from the right **while the screen beneath eases a
  quarter-width left** (iOS parallax, `animate-screen-under`/`screen-back`); back (or
  navigating to a screen already in the stack, e.g. save → home) slides the top screen out
  to the right while the one beneath slides back to rest. Acceptance: all four screens
  transition both directions like iOS; deep links still work.
- [x] **3.2 List item add/remove** — edit screen: newly added stock/task **pops in with a
  scale-up bounce**; deletion **shrinks out** (scale + fade + height collapse) before the save
  fires. Acceptance: add from the add-screens bounces in on return; delete collapses smoothly.
- [x] **3.3 Calendar** — task screen: the calendar card **slides in from the top** when a due
  date is chosen and **slides back out to the top** on "No date". Acceptance: both directions animate.
- [x] **3.4 Segmented control thumb** — the settings track variant gets a real thumb that
  **slides** between options (measure-based, width-aware) instead of an instant background swap.
  Acceptance: clock-format / chart-period / appearance controls animate the thumb.
- [x] **3.5 Gates** — `npm run typecheck && lint && format:check && build` green; doc note in
  `docs/EDITOR_UI.md` §6 recording the motion language.
- [x] **3.6 Consistency fix** — add screens autofocus their input on mount, so the soft
  keyboard rose mid-slide and every add screen felt different from Settings. Replaced with
  one shared `useDeferredFocus` hook (focus after the 400 ms push settles); all screens now
  enter as an identical pure slide.

## Open hardware item (from M7)

- [ ] **7.4 On-Pi acceptance checklist** (`docs/ON_PI_CHECKLIST.md`) — every line checked on
  real hardware: panel refresh at 800×480, 60 s cadence with render in the loop, RSS headroom,
  SD write spot-check, clean-shutdown clear, phone PWA install/edit/push, market freeze.