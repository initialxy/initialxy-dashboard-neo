# AGENTS.md

Guidance for AI coding agents working in this repository.

## What this project is

`initialxy-dashboard-neo` is a spiritual successor of
[`initialxy-dashboard`](https://github.com/initialxy/initialxy-dashboard): time, stocks and
tasks on an always-on **800×480 1-bit e-ink display** (Waveshare 7.5″) driven by a
**Raspberry Pi 3**, configured from an **iPhone-class phone**.

**Current phase: frontend look-&-feel design only.** There is no technical design yet — the
entire repo is a design proposal in `ui_design/`. Data layer, push protocol and rendering
pipeline are intentionally out of scope until the proposal is settled.

## Repository map

| Path | What |
|---|---|
| `ui_design/index.html` | **Start here.** Proposal hub: constraints, e-ink rules, all mockups embedded as live iframes (dashboard, editor light + dark), the design-token spec (editor + dashboard), decisions, open questions. |
| `ui_design/dashboard.html` | Dashboard mockup. Exact 800×480, strictly `#000`/`#fff`, self-contained. Every value is a token in its `:root`. |
| `ui_design/editor.html` | Editor mockup (light). Four phone screens: edit (content + capacity), settings, add stock, add task. |
| `ui_design/editor-dark.html` | Dark mode of the editor — same four screens on a dark palette. The outer page stays light (so the phone bezel reads); only the screens are dark. **Shares editor.html's component CSS verbatim; only `:root` differs.** |
| `ui_design/README.md` | Proposal summary. |

Mockups are self-contained `.html` files — no build step, no bundler. Only external dependency:
Google Fonts (Inter, IBM Plex Mono) via CDN.

## Hard constraints (non-negotiable)

- **Display**: 800×480, pure 1-bit. Every pixel is on or off; the controller dithers anything
  in between. Design only with `#000` and `#fff`.
- **Refresh**: one full-screen repaint per 60 s. No animation, no hover, no scroll. The whole
  board is a single static composition that reprints itself.
- **Dashboard runtime**: headless Chromium on a Pi 3 (quad-core A53, little headroom) — kept
  for flexibility, so the page stays maximally lean: static HTML/CSS, one data fetch, no
  frameworks at render time, minimal DOM, no client-side "smart" layout. The browser is a
  printer, not a layout engine.
- **Editor runtime**: modern iPhone-class device. Full color, radius, shadow, motion and inputs
  are all allowed. The old app's "edit mode in a corner" pattern is dead.

## E-ink design rules (dashboard mode)

1. **Two inks only.** No greys, no opacity, no gradients, no shadows — they arrive as dither
   noise.
2. **Sharp corners.** Border-radius anti-aliases into speckle. The board has no radius; the
   editor does.
3. **Strokes ≥ 2 px** (1 px only where pixel-aligned).
4. **Emphasis = inversion.** Black↔white flips plus weight/size replace "color" for states.
5. **Whole fills beat soft fills.** A 30% fill becomes grey mud.
6. **Texture, not grey.** Empty space is a 45° black/white stripe pattern (4 px ink + 8 px
   paper) — pure 1-bit, reads as a neutral field at distance.
7. **Status with shapes.** ▲▼ triangles, the ■ section marker, dashed baselines.
8. **≥ 12 px type, no italics.** There is no micro step — the floor is 12 px; small text
   loses its strokes entirely under dithering.
9. **Integer pixels, 8 px grid.** Nothing half-pixel; the composition is pre-laid-out.
10. **Optical, not box.** Text line-boxes carry dead space above/below the glyphs, so equal box
    padding reads as unequal gaps. Padding is tuned until *visible ink gaps* measure even — the
    board uses an **8 px ink gap** rhythm.

## Established design decisions

**Dashboard**
- Layout: single full-bleed inverted header band (date | clock+timezone | market readout);
  stocks left, tasks right, on 2 px rules. Every header cell is optically centered (the 42 px
  clock line-box needs a bottom margin to center its ink).
- Stock charts: **scaled to the full card height** — the y-range spans the price line *and* the
  previous-close level, so a prev-close far above/below the line (never intersecting) becomes
  the top or bottom edge. Prev-close drawn as a dotted level with the area between it and the
  price line **filled solid** (the day's move reads as a shape). No endpoint dots.
- Market readout: session-progress bar (trading session 9:30–16:00, America/New_York) under a
  large "Xh:Ym UNTIL MARKET CLOSE" readout, right-aligned to the 20 px inset. When the market
  is closed, readout + bar collapse into a single **MARKET CLOSED** line.
- Task chips: the **actual due date in a box** (not adjectives). Overdue inverts the whole row;
  due today inverts just the chip.
- Tasks have **no done state** — a finished task is simply removed; nothing is checked off,
  struck through or archived on the board.
- Capacity: hard **4 stocks / 6 tasks** (the board can't scroll). Unused task slots fill with
  the 45° stripe texture.
- No footer, no market-open chip, no refresh-rate label: constants don't belong on the board.

**Editor**
- Screen 1: drag handles on every row; uniform card heights; section headers count against
  board capacity ("Stocks · 5 / 4", "Tasks · 5 / 6"); cards beyond capacity keep their
  identical chrome — only the content (text + colors) greys out, no badge — still editable,
  close button stays live. Tapping a card opens it in edit mode — reuses the Add Stock / Add Task
  screens with fields populated and the header switched to "Edit Stock" / "Edit Task" (no
  separate mock needed). Two-tier list spacing: `--row-gap` 12 px within a
  group, `--group-gap` 20 px between groups (section headers and the last card → buttons
  gap).
- Screen 2 (Settings): clock format (24h/12h), market-day bar toggle, chart period
  (1D / 7D / 30D, default 30D), and a single **Push to Dashboard** action.
- Screen 3 (Add Stock — and Edit Stock when opened from a screen-1 card, pre-populated):
  live ticker search — query field, results with name and exchange tag
  (no price/day change: the search API returns identity only, and skipping a second call keeps
  the type-ahead responsive). Fixed-width ticker column keeps names aligned; exchange tag always
  shown; right-side checkbox is accent-filled when the symbol is already on the list (row stays
  legible, no fade). Amber capacity warning when the board is at 4/4.
- Screen 4 (Add Task — and Edit Task when opened from a screen-1 card, pre-populated):
  title composer + due-date chips (No date / Today / Pick a date) +
  month calendar.
- **Dark mode** (`editor-dark.html`): same four screens, dark palette — iOS-style graphite
  surfaces, semi-transparent white hairlines, indigo accent, dark keyboard. Token references:
  open-design `apple` (graphite dark ladder) + `linear-app` (dark-first indigo).
- **No on-phone preview** — the board simply refreshes from whatever is pushed. The web server
  and the headless browser live on the same Pi, so a push is a local write + a refresh.

**Design tokens (editor)** — spec lives in `index.html` §04 (Editor → Design tokens);
the values live in each editor
file's `:root`. The dashboard carries its own separate, much smaller token set (below).
- **One component CSS, two palettes.** Light and dark share every component rule; dark mode
  only overrides `:root`. If a rule needs to differ between modes, promote it to a token
  first — do not fork the CSS.
- **Color**: semantic groups — canvas (`--bg/--card/--inset`), ink (`--fg/--fg-2/--mut/--line`),
  brand (`--accent/--accent-soft/--on-accent`), state (`--up/--down/--warn` + soft tints),
  hardware (bezel/keyboard/homebar). Text is always the full hue; the `-soft` variant is its
  background (light: near-white tint; dark: 12–18 % alpha of the hue). Outer page tokens
  (`--page-*`) are always light in both files, so the phone bezel reads.
- **Type**: Inter for UI, IBM Plex Mono for every live number (prices, changes, dates,
  counters, calendar days). Scale 10/11/13/14/15/16/17/22; weights 500/600/700/800 (mono
  never above 600). Labels: uppercase, +.10em tracking.
- **Spacing**: 4 px scale (4·8·12·16·20·24·32·40·64, named jumps at 96). Named layout
  constants: `--edge` 16, `--row-gap` 12, `--group-gap` 20, `--row-h` 84, `--clear-bot` 96.
  1–2 px only for hairlines/optical tuning.
- **Shape & controls**: radius 6/12/16/18/full; control sizes are fixed component metrics,
  not layout spacing (48/36/28 tap, 40 keycap, 32 day, 44×26 toggle, 80/52 seg span, 22
  checkbox); tap targets and seg spans are named tokens.

**Design tokens (dashboard)** — spec lives in `index.html` §03 (Dashboard → Design tokens);
values
in `dashboard.html`'s `:root`. Two ink tokens (`--ink`/`--paper`) — the host frame around the
stage is presentation, not design tokens. Strokes: `--rule` 2 px (every line), `--dash` 1 5
(prev-close), `--stripe-ink/--stripe-paper` 4/8 px (empty-slot fill, 12 px period).
Type: six steps (12 · 14 · 15 · 17 · 19 · 42), 12 px floor; weights
600 data · 700 mono labels · 800 display; same faces as the editor (Inter + Plex Mono for
every number). Rhythm: `--gap` 8 px ink gap (master, perceived not box),
`--gap-in` 6 px within-element. All 800×480 dimensions are named composition metrics
(header 72 · columns 484/314 · rows 93/62 · edges 20/24/16) — fixed layout, no scale.

**Provenance**: the broadsheet exploration (now deleted) contributed two elements to the
dashboard: the previous-close dotted level + solid fill, and the boxed date chips.

## Open question (only one)

- **Push protocol** — how content/settings travel phone → Pi: HTTP endpoint on the Pi? MQTT?
  Decided at technical-design time.

## Working agreements learned the hard way

- **Always read the user's annotated screenshots first** and interpret the annotations before
  touching code.
- **Spacing feedback is about perceived ink-to-ink gaps, not box gaps.** Measure with pixels
  (render in headless Chrome at 1×, then scan ink rows with Python/PIL) and tune padding until
  the visible gaps are equal — then re-measure to verify.
- The dashboard stage must render at **exactly 800×480** (1:1 pixel mapping); verify row/col
  budgets add up to the integers.
- Keep `index.html` in sync with mockup changes — it is the source of truth for the proposal
  narrative; stale descriptions there are a recurring defect.
