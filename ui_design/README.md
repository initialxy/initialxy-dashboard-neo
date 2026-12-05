# initialxy-dashboard-neo — frontend design proposal

Look-and-feel proposal (no technical design yet) for the spiritual successor of the original
`initialxy-dashboard`: Raspberry Pi 7.5″ e-ink dashboard (800×480, 1-bit, full refresh every 60 s).
800×480 is the **current target, guaranteed to work** — resolution is configuration, not a
code constant, so the layout is expressed as named metrics on an 8 px grid (PRD FR-23).

## Files

| File | What |
|---|---|
| `index.html` | **Start here.** Proposal hub: constraints, e-ink design rules, all mockups embedded (dashboard, editor light + dark), the design-token spec (editor + dashboard), decisions & open questions. |
| `dashboard.html` | The dashboard. Mode: e-ink, exact 800×480, strictly black & white. Inverted header band, stock charts scaled to the full card height with the previous-close level (dotted line + solid fill to the price), 8 px optical spacing throughout, boxed due-date chips (overdue row inverts), session-progress bar under an “until market close” readout, owner-supplied dot-cluster texture tile for unused task slots (`texture.svg`). Capacity: 4 stocks / 6 tasks. |
| `editor.html` | Editor mode, mobile (iPhone-class). Four screens: content editing with capacity counters (overflow cards greyed out); settings (clock format 24h/12h, chart period 1D/5D/1M default 1D — saved on change) + "Push to Dashboard" (reprint trigger only); add-stock ticker search (identity-only results, already-added state, capacity warning); add-task composer (title, due-date chips, calendar, capacity warning). |
| `editor-dark.html` | Dark mode of the editor — same four screens on a dark palette: graphite surfaces, white-on-dark type, indigo accent. |

Both editor files carry **the same component CSS** — dark mode only overrides its `:root`
palette. Every color, size and gap in them references the design tokens documented in
`index.html` §04 (Editor → Design tokens): 4 px spacing scale, Inter / Plex Mono type
scale, semantic color groups, named control sizes.

`dashboard.html` has its own token set, small by design: two inks, a 6-step type scale with a 12 px floor (same faces), the 8 px ink-gap rhythm, and named 800×480 composition metrics — also documented in
§03 (Dashboard → Design tokens).

## Constraints honored

- **1-bit display**: the dashboard mockup uses only `#000`/`#fff` — no grey, opacity, gradient,
  radius or shadow. "Grey" empty space is the 1-bit dot-cluster texture tile, which is still
  1-bit.
- **60 s refresh**: every composition is a static full-screen layout; zero animation anywhere
  on the dashboard mockups.
- **Pi 3 lean mode**: the dashboard mockup is plain static HTML/CSS/SVG with zero JavaScript
  (one CDN font load), trivial DOM — the render target is a browser used as a printer.
- **Unrestricted editor**: the editor mockup uses full color, radius, shadow and modern
  mobile UX patterns.

## External deps (CDN only)

- Google Fonts: Inter, IBM Plex Mono

Open each file directly in a browser; no build step.
