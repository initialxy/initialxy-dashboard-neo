# EDITOR_UI — editor PWA component architecture

**Status:** Plan — governs the A-6 build (`frontend/`).
**Look source:** [`../ui_design/editor.html`](../ui_design/editor.html) ·
[`../ui_design/editor-dark.html`](../ui_design/editor-dark.html) · token spec
[`../ui_design/index.html`](../ui_design/index.html) §04. Look & feel only — the mockups are
**never** a code base; every value below is re-expressed as a theme token, no markup/CSS copied.

## 0. The three rules (and how they're enforced)

1. **Theme first.** The mock's design becomes the shadcn theme as closely as possible: every
   color, radius, shadow, font size and tracking in the mockups is a token in
   `globals.css` (`:root` + `.dark`). Components consume semantic utilities
   (`bg-card`, `text-muted-foreground`, `rounded-xl`), never raw hex or arbitrary values.
2. **Reuse shadcn.** Every pattern that a shadcn primitive already covers is built on it
   (Button, Badge, Card, Command, Calendar, Alert, ToggleGroup, Separator, Skeleton, Sonner,
   Textarea, Input). shadcn components are copied into the repo and extended **only** through
   their CVA variant tables — never restyled ad hoc.
3. **No one-off styling for recurring patterns.** A pattern that appears twice or more is
   encapsulated as an app-level component (§4) and reused everywhere. One-offs are allowed
   but must be justified; anything visual that recurs gets a token, not a class.

Enforcement: no arbitrary Tailwind values (`p-[13px]`, `text-[#fff]`) — token or bust; new
`ui/` files come from `npx shadcn@latest add`; app composites live in `src/components/` and
are listed in §4; a new visual pattern meeting a second occurrence blocks the PR until
extracted.

---

## 1. Token → theme mapping (`globals.css`)

shadcn semantic variables, exact mock values. Extended tokens (shadcn has none) are listed
last; they exist so state colors are semantic, not ad hoc.

| Theme token | Light (`:root`) | Dark (`.dark`) | Mock source |
|---|---|---|---|
| `--background` | `#eef1f6` | `#14161c` | `--bg` |
| `--foreground` | `#101828` | `#f4f5f7` | `--fg` |
| `--card` / `--card-foreground` | `#ffffff` / `#101828` | `#1e2128` / `#f4f5f7` | `--card` |
| `--popover` / `--popover-foreground` | `#ffffff` / `#101828` | `#1e2128` / `#f4f5f7` | cards on overlays |
| `--primary` / `--primary-foreground` | `#2e4de6` / `#ffffff` | `#466ef1` / `#ffffff` | `--accent` / `--on-accent` |
| `--secondary` / `--secondary-foreground` | `#f2f4f7` / `#475467` | `white 8%` / `#a6adb8` | `--inset` / `--fg-2` |
| `--muted` / `--muted-foreground` | `#f2f4f7` / `#98a2b3` | `white 8%` / `#6d7480` | `--inset` / `--mut` |
| `--accent` / `--accent-foreground` | `#d9dffb` / `#2e4de6` | `indigo 18%` / `#466ef1` | `--accent-soft` — light value is indigo 18 % over white, for parity with dark; the mock's `#edeffd` sat within ~1 RGB of the page background, making accent hovers invisible |
| `--destructive` / `--destructive-foreground` | `#e11d48` / `#ffffff` | `#fb7185` / `#ffffff` | `--down` |
| `--border`, `--input` | `#e4e7ec` | `white 8%` | `--line` |
| `--ring` | `#2e4de6` | `#466ef1` | focus = accent |
| *ext* `--success` / `--success-soft` | `#0e9f6e` / `#ecfdf3` | `#34d399` / `green 14%` | `--up` |
| *ext* `--danger-soft` | `#fff1f2` | `rose 14%` | `--down-soft` |
| *ext* `--warning` / `-soft` / `-border` / `-text` | `#f79009` / `#fffaeb` / `#f8ddb0` / `#b25e09` | `#fbbf24` / `amber 12%` / `35%` / `#fbbf24` | `--warn*` |

Three ink levels matter in the mock (`--fg`, `--fg-2`, `--mut`). They map to
`--foreground`, `--secondary-foreground`, `--muted-foreground` — no custom ink tokens.

**Shape & type scale** (Tailwind v4 `@theme` keys — standard utilities, custom scale):

- Radius: `--radius-md: 6px` (tags) · `--radius-lg: 12px` (controls) · `--radius-xl: 16px`
  (buttons) · `--radius-2xl: 18px` (cards) · pills use `rounded-full`. Mock's 4 px spacing
  scale **is** Tailwind's default spacing scale — no tokens needed.
- Shadows: `--shadow-card` (two-layer, mock `--shadow`) and `--shadow-accent` (primary
  button); dark variants swap to black shadows per `editor-dark.html`.
- Type: `--text-micro: 10px` · `--text-caption: 11px` · `--text-body: 13px` ·
  `--text-title: 14px` · `--text-symbol: 15px` · `--text-lead: 16px` · `--text-input: 17px` ·
  `--text-display: 22px`; weights 500/600/700/800 = `font-medium/semibold/bold/extrabold`;
  `--tracking-label: .1em` for uppercase labels.
- Fonts: `--font-sans: Inter` · `--font-mono: 'IBM Plex Mono'`, both **self-hosted** (same
  woff2 discipline as the board; no Google Fonts on a LAN appliance). The "live numbers in
  mono" rule is a convention: prices, changes, dates, calendar days use
  `font-mono`.

Dark mode: class strategy (`.dark` on `<html>`), system or explicit preference (FR-14) via
`next-themes`. Dark differs **only** in the variable blocks — exactly like the mockups.

---

## 2. shadcn primitives adopted (via CLI, copied into repo)

| shadcn component | Used for | Extension needed |
|---|---|---|
| `button` | every button: primary block (Push, Add Stock/Task), ghost `＋ Stock`, icon buttons | sizes: `icon-sm` (28 px), `xl` (48 px tap); variant `destructive-soft` (rose-soft bg, rose fg) |
| `badge` | change chips, due-date pills, exchange tags | variants `up`/`down` (soft tints), `mono` sizing |
| `textarea` | task title composer | none |
| `calendar` (react-day-picker) | month calendar, screen 4 | day cells in `font-mono`, selected day = accent circle (via its documented `classNames` props) |
| `alert` | capacity warning | variant `warning` (amber tokens) |
| `toggle-group` | segmented controls (single-select) | none (themed via tokens) |
| `separator` | settings row dividers | none |
| `skeleton` | search-result loading rows | none |
| `sonner` | save-failure toasts (ARCH §5.1) | none |

Deliberately **not** adopted: `scroll-area` (phones scroll natively; the mock's hidden
scrollbar is native behavior), `dialog`/`sheet` (no modals in the settled design), `switch`
(the mock's `.toggle` CSS has no user since the Market-day toggle was removed), `tooltip`
(no hover on phones), `select`/`tabs` (segmented + chips cover every choice pattern),
`card`/`input`/`label`/`command` (Q4.1: the stock/task/search rows and the type-ahead are
plain project components/elements — the mock's results are list rows, not a cmdk dropdown;
the shadcn copies were deleted along with their stranded deps `cmdk`, `@base-ui/react`,
`date-fns` and the individual `@radix-ui/react-*` packages — the code imports the `radix-ui`
umbrella only).

---

## 3. Mock pattern → component map

| Mock class(es) | Built as | On top of |
|---|---|---|
| `.nav` `.title` `.iconbtn` `.cancel` `.sbar` | `AppScreen` (nav slot: centered title, leading `IconButton`, trailing `IconButton`/Cancel text; scroll slot; sticky bottom-bar slot with the mock's fade gradient) | `Button` |
| `.card.off` `.trow.off` | `StockCard` / `TaskRow` `muted` prop (same chrome, muted content) | `Card`, `Badge` |
| `.sec` `.rlabel` | `SectionHeader` (uppercase `--tracking-label`, capacity counter in the same size with muted color, optional `+ Add`) | — |
| `.grip` | `Grip` (drag handle, dnd-kit listeners) | `Button` icon-sm ghost |
| `.del` | delete button inside row shells | `Button` destructive-soft icon-sm |
| `.chip.up/.down` | `ChangeChip` | `Badge` variant |
| `.dpill` (+today/overdue) | `DuePill` (variants: plain/today/overdue/none) | `Badge` |
| `.botbar` `.btn.primary/.ghost` | `AppScreen` footer; buttons via shadcn variants | `Button` |
| `.setcard` `.setrow` | `SettingsCard` / `SettingsRow` (label + sub + control slot) | `Card`, `Separator` |
| `.seg` (track style) | `SegmentedControl variant="track"` | `ToggleGroup` |
| `.dchips` (pill style) | `SegmentedControl variant="chips"` — same primitive, two visual variants | `ToggleGroup` |
| `.searchbar` `.sres` `.sres.added` | `TickerSearch` + `SearchResultRow` (fixed 64 px ticker column; added = muted + non-selectable) | `Command` |
| `.capwarn` | `CapacityWarning` (text pattern recurring on both add screens) | `Alert` warning |
| `.tinput` | task composer | `Textarea` |
| `.cal*` | shadcn `Calendar`, themed | `Calendar` |
| `.spark` (editor sparkline) | `Sparkline` — attribute-styled SVG (same discipline as the board charts) | — |

## 4. App-level composite components (`src/components/`)

1. **`AppScreen`** — the recurring screen chrome (nav / scroll / bottom bar). All four screens.
2. **`IconButton`** — circular card-bg/border/shadow button (back, gear). Wraps `Button`.
3. **`SectionHeader`** — uppercase label + muted same-size capacity counter + optional add action.
4. **`RowShell`** — grip + content slot + delete button; the stock/task rows' shared skeleton.
5. **`StockCard`** — `RowShell` + symbol/price (`font-mono`), `Sparkline`, `ChangeChip`, `muted`.
6. **`TaskRow`** — `RowShell` + title (+ sub line), `DuePill`, `muted`, overdue text tint.
7. **`ChangeChip` / `DuePill`** — thin `Badge` wrappers encoding the chip vocabularies.
8. **`CapacityWarning`** — `Alert`-warning wrapper with the recurring capacity copy.
9. **`TickerSearch` / `SearchResultRow`** — search-bar card (icon + input + clear)
   plus a **separate results list** under the mock's `RESULTS` header (not a dropdown —
   the mock lays results out as list rows); hits from `GET /api/market/search`
   (server caches: last 100, 12 h TTL).
10. **`SegmentedControl`** — single-select `ToggleGroup`, variants `track` (settings) /
    `chips` (due date). One primitive for "choose one of N" everywhere.
11. **`SettingsCard` / `SettingsRow`** — grouped settings rows with dividers.
12. **`Sparkline`** — tiny SVG line, attribute-styled, `font`-agnostic.
13. **`Toaster` + `toast()` helper** — sonner, wired to API-error toasts.

Data hooks (presentational UI stays dumb): `useDashboard` (boot `GET /api/dashboard`),
`useQuotes` (edit-screen stock rows: `GET /api/quotes` at the settings chart period —
mock screen 1 shows price/sparkline/change), `useTickerSearch` (debounced, TTL-cached),
`useReprint` (POST + toast on failure). Optimistic
list-replace `PUT`s keep saves snappy; failed saves toast, never drop (ARCH §5.1).

## 5. Screens → composition

- **Edit** — `AppScreen` (title *Dashboard*, gear) → `SectionHeader`+`StockCard[]` (dnd-kit
  sortable) → `SectionHeader`+`TaskRow[]` → footer `Button ghost` + `Button primary`.
- **Settings** — `AppScreen` (back, *Settings*) → `SettingsCard` with two `SettingsRow`s
  (`SegmentedControl track`) → footer `Button primary block` *Push to Dashboard*.
- **Add/Edit stock** — `AppScreen` (back, title, Cancel) → `TickerSearch` →
  `CapacityWarning` (at 4/4) → results list → footer block button. Add and edit are the same
  component, pre-populated (mock's own note); routes `/stock/new`, `/stock/:symbol`.
- **Add/Edit task** — `AppScreen` → `Textarea` → `SectionHeader` *Due date* →
  `SegmentedControl chips` → `Calendar` when *Pick a date* → footer block button. Same
  reuse for edit.

Reordering uses **dnd-kit** (the dependency behind shadcn's own sortable-list recipe); list
order is the stored `ord` (FR-12), sent as list-replace `PUT`s.

## 6. Conventions & guardrails

- Tokens only: no hex, no arbitrary values; extended state tokens (§1) cover up/down/warn.
- `ui/` = shadcn copies, extended only via CVA variants; `components/` = §4 composites.
- Every color/state/radius/shadow/size traces to a §1 token; if it can't, it's a one-off and
  needs a comment saying why.
- Dark mode touches only `.dark` variable blocks.
- Numbers in mono; labels uppercase + `--tracking-label`; tap targets ≥ 28 px (48 primary).
- **One focus glow, everywhere**: `focus-visible:ring-2 ring-primary` with a transparent
  border (`focus-within`/`has-focus` equivalents for containers). No 3 px translucent shadcn
  ring, no per-variant focus colors — `aria-invalid` destructive tints are the only exception.
- **One press bounce, everywhere**: the `press` utility (`globals.css`) — 120 ms springy
  scale-down on `:active`, mock's `.btn:active{scale:.97}` pattern. Applies to buttons,
  inputs, textareas, toggle chips and clickable rows; `prefers-reduced-motion` drops the
  transform transition. No ad-hoc `active:scale-*` per component.
- **Motion language (iOS)**: all screen/list motion uses the iOS ease `--ease-ios`
  (`cubic-bezier(0.32,0.72,0,1)`); overshoot bounce uses `cubic-bezier(0.34,1.56,0.64,1)`.
  The named animations (`--animate-screen-in/out`, `screen-under/back`, `pop-in`,
  `shrink-out`, `calendar-in/out` in `globals.css`) are the only motion vocabulary — no
  bespoke keyframes per component, and every one carries a `motion-reduce:animate-none`
  companion. Screen push/pop lives in `components/screen-stack.tsx` (stack pruned to one
  layer deep; the top screen plays its exit before unmount). The push is a paired motion:
  the incoming screen slides in from the right while the screen beneath eases a
  quarter-width left (`animate-screen-under`); on pop that base screen slides back from its
  offset to rest (`animate-screen-back`) — the iOS parallax. List adds pop in with a delayed bounce so the
  bounce is visible **after** the add-screen's exit reveal; removes play shrink-out first
  and fire the optimistic save only after it. Sliding surfaces (the calendar card) slide
  inside an `overflow-hidden` wrapper — clipped by their own top edge, never gliding over
  the controls above. The settings segmented control's thumb is
  measure-based and slides (`transition-[left,width]`) between options.
- **Pushed screens enter as a pure slide**: no screen-level or content animation may
  play during the stack transition. Inputs on pushed screens focus via
  `useDeferredFocus` (after the 400 ms slide), never `autoFocus` — a keyboard rising
  mid-slide made add screens feel different from input-less ones.
- Visual parity: each screen screenshot-reviewed against its mock during build (the mock is
  the spec, but re-expressed — the AGENTS.md rule, applied to the editor).
## 7. Board vocabulary (cross-language contract)

The board (Jinja/Python) and the editor (React/TS) render the same visual
vocabulary. The two implementations are deliberately separate engines — this
table is the shared spec, and changing a format on one side without the other
must fail a test (server: `test_board_vocabulary_matches_editor_formats` in
`server/tests/test_render.py`; frontend: fold the mirror assertions into the
5.4 vitest suite).

| Item | Board implementation | Editor implementation | Format |
|---|---|---|---|
| Change chip | `_change_str` — `server/render/board.py` | `ChangeChip` — `components/change-chip.tsx` | `▲ 2.22%` / `▼ 0.51%`: glyph, space, absolute value, 2 decimals, `%`; sign ≥ 0 is up |
| Due-date chip | `_due_str` — `server/render/board.py` | `DuePill` — `components/due-pill.tsx` | `MAR 24`: month abbrev. uppercased + space + zero-padded day (`%b %d`); `—` when no date |
| Clock | `_clock_str` — `server/render/board.py` | — (board only) | 24 h `15:52`; 12 h `3:52 PM` (no leading zero) |
| Countdown | `_until_close_label` — `server/render/board.py` | — (board only) | `2:35 UNTIL MARKET CLOSE` |
| No data | price `—`, empty change, `.nodata` cell — `board.py` + `board.html.j2` | — (editor shows its own empty states) | `NO DATA` in the chart cell |
