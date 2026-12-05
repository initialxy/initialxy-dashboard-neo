# TODO — execution plan

**Status:** Milestones M0–M8 and phases N1–N3 all landed (see `git log`). This file now carries
the next phase: **code quality & engineering excellence (Q1–Q6)** — a full-codebase review
result. **Nothing in this phase changes behavior, look, or contracts** — every item is
refactor / cleanup / test / guardrail work. The open hardware item (7.4) stays at the bottom.
**How to use:** check items off as they land; each item carries file paths and an acceptance
bar. If an item changes a settled decision, update the governing doc **first** (sync agreement
in [`AGENTS.md`](AGENTS.md)), then the code.

## Context map — which doc governs what

| Doc | Governs |
|---|---|
| [`docs/PRD.md`](docs/PRD.md) | Requirements: FR-1…23, NFR-1…8, components A-1…A-6. The contract. |
| [`docs/ARCH_DESIGN.md`](docs/ARCH_DESIGN.md) | Technical design: stack, component map, render pipeline, API, storage. |
| [`docs/EDITOR_UI.md`](docs/EDITOR_UI.md) | Editor PWA component architecture: tokens, primitives, composites, guardrails. |
| [`ui_design/`](ui_design/index.html) | Look & feel **only** — never a code base. |
| [`AGENTS.md`](AGENTS.md) | Hard constraints, working agreements, sync rules. |

## Completed history (compressed)

M0–M8 + N1–N3 landed: strict static gates, SQLite store, `MarketProvider` (yfinance),
WeasyPrint renderer + charts + Jinja board + parity gate, vendor display driver, FastAPI +
phase-locked scheduler + typed contract codegen, full editor PWA (four screens, light/dark,
iOS motion pass, optimistic saves), dot-grid texture, systemd + deploy + CI. Context worth
keeping: 800×480 guaranteed, 1-bit, 4 stocks / 6 tasks, 60 s phase-locked reprints, greyscale
pipeline with panel-side binarization (FR-20), plain-JSON same-origin API on port 8010,
Python 3.13 / React 19 + Vite + Tailwind v4 + shadcn.

---

## Q1 — Python: unify service assembly & kill the duplicated board path

The composition graph is assembled in **three** places (`server/main.py::build_services`,
`server/tests/test_app.py::client`, `scripts/dump_openapi.py`), and the
"doc → snapshots → HTML" step is implemented **twice** (`Pipeline.render_board` in
`main.py` and `_board_html()` in `app.py`). The app-facing `Service` dataclass also carries
`renderer` and `display` fields that **no route ever reads** — which is exactly why both
`test_app.py` and `dump_openapi.py` are forced to fabricate renderer/display stand-ins.

- [x] **1.1 One board-pipeline owner, one app-facing view.** Introduce a single
  `BoardController` (or fold into `Pipeline`) that owns `config/store/market` and exposes
  `render_bitmap() -> Bitmap` plus `board_html() -> str`; `Pipeline.render_board` becomes
  controller + renderer + display, and `app.py::_board_html` calls the same controller
  method. Split the app-facing dependency struct so routes declare only what they use
  (`config`, `store`, `market`, `scheduler?`) — drop `renderer`/`display` from it. Then
  simplify `dump_openapi.py` and the `test_app.py` fixture (no fake renderer needed).
  Acceptance: one implementation of the doc→snapshot→HTML chain; no route-visible
  renderer/display; `check.sh` + pytest green; `--once`, `--no-display`, `/board` behave
  identically (manual smoke on dev box).
- [x] **1.2 One market-session model.** Session math exists three times:
  `MarketService.is_open` / `_polling` (`server/market/service.py`) and
  `_market_readout` (`server/render/board.py`) each parse `"HH:MM"` strings, check
  weekdays and compare times with *different* mechanisms (string compare vs minute
  arithmetic). Extract one `MarketSession` value (e.g. `server/market/session.py`) built
  from `MarketConfig` + `now`: `is_open`, `progress` (0–1), `until_close`, and the
  post-close-grace predicate the service needs. Both the fetch discipline and the board
  header consume it. Acceptance: no `"HH:MM"` parsing or weekday math outside the new
  module; existing `test_market_service.py` + a new unit test for the shared model
  (open/edge minutes/weekend/grace) green.
- [x] **1.3 Dead parameters and dead returns.** `board_html(settings=…)` is never passed by
  any caller (always falls back to `doc.settings`) — remove the parameter.
  `parity.py` passes `metrics=None` explicitly — drop it. `_market_readout` returns a
  `"MARKET CLOSED"` label that no caller uses (the template hard-codes the string) — after
  1.2 the session model owns presentation labels or drops them; one source either way.
  `server/models.py::__all__` exports `BaseModel` (unused) — drop.
- [x] **1.4 `Store.put_settings` is a silent-drop trap.** It hand-lists the two settings
  fields; any future `Settings` field would be persisted only after a manual store edit.
  Derive the row set from `Settings`' model fields (StrEnum → `.value`) so the store can't
  drift from the contract. Acceptance: a test asserting **every** `Settings` field
  round-trips through the store (fails loudly when a field is added without coverage).
- [x] **1.5 `main.py --once` skips `display.close()`** while `_serve` does it in `finally`.
  Make the one-shot path use the same teardown (or a shared `shutdown` helper). Minor, but
  it's the kind of asymmetry that bites on a panel swap.
- [x] **1.6 `Store`'s three writers repeat the same shape** (lock → transaction → DELETE →
  executemany). Extract one `_replace(table, insert_sql, rows)` helper; `put_settings` (see
  1.4) becomes a field-derivation call into it. Acceptance: one write path, three thin
  callers; existing store tests green.

## Q2 — Renderers & parity: one Chromium launcher, one chart-box truth

- [x] **2.1 `ChromiumRenderer` is dead code in production, and `gen_baseline.py` re-implements
  it.** `renderer.py::ChromiumRenderer` ("baseline oracle & fallback") has zero call sites;
  `scripts/gen_baseline.py` builds its own Chromium command with *slightly different* flags
  (`--virtual-time-budget`, different temp handling) — silent drift between the oracle and
  the tool that regenerates the baseline. Extract the headless-shot mechanics (binary lookup,
  flag list, temp profile, size validation) into one shared helper used by both
  `ChromiumRenderer` and `gen_baseline.py`; give `ChromiumRenderer` the
  virtual-time-budget option so it can genuinely serve as the oracle. Acceptance: exactly one
  place assembles Chromium flags; parity still green; a test (or the parity script itself)
  proves the oracle path renders the fixture.
- [x] **2.2 `SPARK_H`/`SPARK_W` vs `BoardMetrics.spark_h`.** The chart design box
  (`server/render/charts.py`) and the board metrics (`server/render/board.py`) each declare
  the 55 px chart height. Unify: `BoardMetrics` should be the single source (charts receive
  the box height, or an assertion/test ties them together). Acceptance: changing the metric
  cannot leave the SVG box behind.

## Q3 — Packaging & scripts: kill the `sys.path` hacks

`scripts/parity.py`, `scripts/parity_fixture.py` and `scripts/dump_openapi.py` each do
`sys.path.insert(0, REPO)` because the project has no installable metadata — `pyproject.toml`
has only `[tool.*]` tables, dependencies live in `server/requirements.txt`, and each script
re-derives `REPO`.

- [x] **3.1 Add `[project]` metadata** (name, version, `requires-python = ">=3.13"`, runtime
  deps mirroring `server/requirements.txt`) so `.venv/bin/pip install -e .` makes `server`
  importable everywhere; delete the `sys.path` hacks and the per-script `REPO` derivations
  (keep a single `repo_root` helper only where a *file path* is genuinely needed, e.g.
  `config.json`, `ui_design/`). Update `scripts/check.sh`, `gen_api.sh`, CI and
  `docs/DEPLOY.md` to the editable-install flow. Acceptance: `python -c "import server"`
  works from any cwd inside the venv; no script contains `sys.path.insert`; CI green.
- [x] **3.2 Consolidate dependency declarations.** Decide the single source of truth for
  runtime deps (recommended: `[project].dependencies` in `pyproject.toml`, with
  `requirements-pi.txt` reduced to the Pi-only extras) and make CI install from it.
  Acceptance: no dep list exists in two files.

## Q4 — Frontend: bloat, duplication, layering

- [x] **4.1 Delete unused shadcn components and dependencies.** Unused primitives:
  `card.tsx`, `command.tsx`, `dialog.tsx`, `input.tsx`, `label.tsx` (zero imports). That
  strands dependencies: `cmdk`, `@base-ui/react`, all seven individual `@radix-ui/react-*`
  packages (the codebase imports the `radix-ui` umbrella), and `date-fns` (no importer).
  Remove all of it. Acceptance: `npm ls` clean, `build` + `typecheck` green, bundle smaller.
- [x] **4.2 Deduplicate the optimistic-save trio.** `use-dashboard.tsx` repeats the same
  optimistic set → PUT → rollback → toast block three times (`saveStocks`, `saveTasks`,
  `saveSettings` — the third inlined in the memo). Extract one
  `optimisticListSave(endpoint, patch)` helper; also fix the stale-closure footgun the
  current `[doc]`-dependent callbacks carry (rollback captures `before = doc` at render
  time; two rapid saves can roll back to a stale snapshot — a functional-`setState`
  rollback fixes it). Acceptance: one save path; a rapid double-save failure rolls back to
  the *latest* server-known state.
- [x] **4.3 Toast copy contradicts behavior.** *(Copy fixed: "Your edit was reverted. Please
  try again." — retry remains a product decision.)* `toast.tsx` says "Your edit was kept locally;
  it will retry." — but the code rolls the edit back and never retries. Either implement
  the retry (queue + resend on next failure-free tick) or fix the copy to say the edit was
  reverted. Recommendation: fix the copy now; retry is a product decision. Acceptance: the
  toast describes exactly what happened.
- [x] **4.4 Capacity constants live in the wrong layer.** `MAX_STOCKS`/`MAX_TASKS` are
  exported from `screens/edit-screen.tsx` and imported by `stock-screen.tsx` and
  `task-screen.tsx` (a screen importing a screen), while the server has its own private
  copies in `render/board.py`. Move to `src/lib/board.ts`; add a **drift guard**: a server
  test asserting the API contract (or a shared constant file) matches the frontend values —
  the board silently slicing at 4/6 while the editor allows 5 is a contract bug waiting to
  happen.
- [x] **4.5 Extract the edit-screen list-motion state machine.** *(Done: `useRowMotion`
  hook owns one id scheme `stock:<symbol>` / `task:<index>` for React keys, dnd ids and
  enter/exit bookkeeping; `SortableRow` spreads attributes on the wrapper only. Hook unit
  test folds into 5.4 vitest.)* `edit-screen.tsx` is 377
  lines; ~150 are hand-rolled enter/exit motion bookkeeping (`seenRef`, `enteringKeys`,
  `exitingKeys`, `REMOVE_MS`/`ENTER_MS` timers) duplicated structurally for stocks and
  tasks, with **three different row-id schemes** for the same rows (React keys
  `${i}:${title}`, dnd ids `task-${i}`, exit keys `task:${i}:${title}`). Extract one
  `useRowMotion` hook (or a small `ListMotion` component) owning one id scheme; also fix
  `SortableRow` spreading `{...attributes}` on the wrapper **and** passing
  `{...listeners, ...attributes}` into the grip (duplicate aria attributes on two
  elements). Acceptance: one id scheme, one motion implementation serving both lists, no
  attribute double-spread; behavior identical (manual check + new hook test, see 5.4).
- [x] **4.6 Small component cleanups.** *(Done: `duePresentation` computes label+variant,
  one `<Badge>` renders; all JS motion durations — `EXIT_MS`, `FOCUS_DELAY_MS`,
  `REMOVE_MS`, `ENTER_MS`, `CALENDAR_EXIT_MS` — live in `src/lib/motion.ts`, each tied to
  its CSS token.)* `due-pill.tsx` has four near-identical `<Badge>`
  branches — compute the variant and render one element. Motion durations are magic numbers
  in three files (globals.css 400 ms keyframes, `screen-stack.tsx` `EXIT_MS = 420`,
  `use-deferred-focus.ts` `FOCUS_DELAY_MS = 450`) — collect into one `src/lib/motion.ts`
  with a comment tying each to its CSS token. Acceptance: no duration constant exists
  outside `motion.ts`; visuals unchanged.

## Q5 — Tests: tighten coverage where it's thin

- [x] **5.1 Coverage measurement + floor.** *(Baseline 83 %; floor 80 with
  headroom, raised after 5.2. `fail_under` lives in pyproject; CI runs
  `pytest --cov`.)* Add `pytest-cov` (and `coverage` config in
  `pyproject.toml`), record the current baseline, and set a floor that only ratchets up.
  Add `--cov-fail-under` to the CI test step. Acceptance: CI fails below the floor; the
  floor is a number a human chose, not a default.
- [x] **5.2 Fill the server test gaps** *(all six named tests: SPA fallback +
  500 shape + partial quotes in `test_app.py`, pipeline isolation + main plumbing
  in `test_main.py`, migration v0/legacy in `test_store.py` — the last needed
  `CREATE TABLE IF NOT EXISTS` so a stamp-less legacy DB reopens cleanly.
  Coverage 83 % → 90 %; floor ratcheted to 90.)* (each currently unexercised):
  - `_SPAStaticFiles` deep-link fallback (`/task/new` serves `index.html` when `dist`
    exists — build a tiny fake dist in a tmp dir);
  - the generic 500 exception handler (route raises → `{"error": …}` shape);
  - `Pipeline.render_board` failure isolation (broken renderer/display ⇒ logged, no raise);
  - `main.py` argument plumbing (`--once` exit path with fakes, `--static` provider wiring);
  - `Store` migration path (`user_version` upgrade branch — write a v0 DB, reopen);
  - `/api/quotes` with a partially-missing snapshot set (one symbol NO DATA, one with data).
  Acceptance: each gap has a named test; all green under the new coverage floor.
- [x] **5.3 Test-fixture fidelity.** *(The `test_app.py::FakeRenderer` is gone — the
  current `_FakeRenderer` (test_main.py) already returns `"L"`; the parity-script
  `"1"` conversions are deliberate printer-side binarization. Mid-test imports in
  `test_render.py` hoisted.)* `test_app.py::FakeRenderer` returns mode `"1"` images —
  the pipeline contract is greyscale `"L"` (FR-20, asserted in `test_render.py`). Make the
  fake return `"L"`. Also hoist the mid-test imports in `test_render.py`
  (`datetime`/`ZoneInfo`/`SPARK_W` inside test bodies) to module top.
- [x] **5.4 Frontend test infrastructure.** *(Done: `vitest` + `@testing-library/react` +
  `jsdom` wired via `vite.config.ts` (`test` block, jsdom env); scripts `test`/`test:watch`;
  CI step in the `frontend` job. 33 tests / 8 files: `use-dashboard` (boot, optimistic
  apply, rollback+toast, rapid double-save locking in 4.2, push-failure toast),
  `use-ticker-search` (debounce, stale discard, empty query), `use-row-motion` (initial fill,
  enter on grow, no enter on reorder, exit-then-commit), `screen-stack` — classification
  extracted as pure `nextEntries(prev, location)` and tested for push/prune/pop-by-key/
  pop-by-pathname/top-no-op; `lib/date` (`todayISO`), `lib/list-ops` (all five helpers),
  and the 7.3 vocabulary mirrors `ChangeChip`/`DuePill`.)* There are zero frontend tests. Add
  `vitest` + `@testing-library/react` + `jsdom` (scripts: `test`, `test:watch`; CI step in
  the `frontend` job). Initial suite, highest-value first:
  - `use-dashboard`: optimistic apply, rollback + toast on failure, rapid double-save
    (locks in 4.2's fix);
  - `use-ticker-search`: debounce, stale-response discard, empty query;
  - `use-row-motion` (from 4.5): enter/exit sets, timer cleanup;
  - `screen-stack`: push/prune/pop classification from router locations (pure logic);
  - `lib/date`: `todayISO` shape.
  Acceptance: `npm run test` runs in CI; suite passes on the first wiring commit.

## Q6 — Guardrails: make the regressions structurally hard

- [x] **6.1 ESLint React Hooks plugin.** *(Done: `eslint-plugin-react-hooks`
  `rules-of-hooks` + `exhaustive-deps` as errors; the two intentional deviations —
  `use-quotes`' key-encoded deps and `use-row-motion`'s join-signature deps — carry
  scoped, explained `eslint-disable-next-line` exemptions. Verified: a conditional
  `useState` probe fails lint.)* `useQuotes` relies on a hand-documented
  "`key`-instead-of-`symbols`" dependency convention that no linter checks — the exact
  category of bug `react-hooks/exhaustive-deps` exists for. Add `eslint-plugin-react-hooks`
  (recommended + rules-of-hooks) with a scoped, commented exemption only where the
  convention is intentional. Acceptance: hook violations fail lint; the exemption is a
  one-line, explained disable.
- [x] **6.2 Enforce "the typed client is the only fetch".** *(Done:
  `no-restricted-globals` for `fetch`/`XMLHttpRequest` + `no-restricted-imports` for
  `axios`/`node-fetch`, each with a message pointing at `@/api/client`. Verified: a stray
  `fetch(` fails lint.)* The ARCH §5.1 rule "no bare
  `fetch` outside `api/client.ts`" is a comment today. Add
  `no-restricted-globals: fetch` (and `no-restricted-imports` for `axios`/`XMLHttpRequest`)
  in ESLint. Acceptance: a stray `fetch(` fails lint.
- [x] **6.3 Dependency-hygiene gate in CI.** *(Done: `depcheck` devDep + `npm run
  depcheck` + CI step; `.depcheckrc` documents the two deps depcheck cannot see
  (`openapi-typescript` via `gen_api.sh`, `tailwindcss` via the CSS `@import`). Pruned
  three genuinely unused deps in the process: `clsx`, `tailwind-merge` (the `cn` package
  bundles its own) and `tw-animate-css` (nothing imports it). Verified: installing an
  unused dep fails the gate.)* Add `depcheck` (or `npm ls` + a size check) to
  the frontend CI job so unused dependencies (the Q4.1 class of rot) can't reaccumulate
  silently. Acceptance: re-adding an unused dep fails CI.
- [x] **6.4 Import-boundary test.** *(Done: `server/tests/test_architecture.py` — three
  `ast`-based invariants: yfinance imported only by its provider; `epaper` never at module
  top level anywhere in `server/` + `scripts/`; `server/render/` never imports FastAPI.
  Verified: probe files violating each invariant fail loudly. Suite now 109 tests,
  coverage 90.47 %.)* The codebase claims invariants that nothing enforces:
  "only `yfinance_provider.py` imports yfinance", "vendor `epaper` is imported only inside
  `EPDDisplay.init()`" (partially tested). Add one small `test_architecture.py` using
  `ast` to assert: yfinance imported only by its provider module; `epaper` never imported
  at module top level anywhere; `server.render` never imports FastAPI. Acceptance: the
  invariants fail loudly when violated.
- [x] **6.5 Pre-commit runs whole-project mypy on every staged `.py` — fine — but CI's
  *(Done: found and fixed the real gap — `[tool.mypy] files` was `["server"]` only, so
  `scripts/` (its post-Q3 home) was never type-checked; now `["server", "scripts"]` with
  `scripts/__init__.py` added to disambiguate module names — 42 files, zero errors. Gate
  map documented as a comment block atop `ci.yml`: python job = check.sh + pytest/cov +
  parity; contract job = drift check; frontend job = lint/format/typecheck/vitest/depcheck/
  build; pre-commit hook = fast staged half. Verified: check.sh, pytest (109), parity PASS,
  frontend gates all green.)*
  frontend job never runs tests (until 5.4) and `check.sh` ignores `scripts/`'s new
  home.** After 3.1/5.4, re-verify `.githooks/pre-commit`, `scripts/check.sh` and
  `.github/workflows/ci.yml` cover: python gates, pytest+cov, parity, contract drift,
  frontend lint/format/typecheck/**test**, depcheck. Acceptance: one paragraph in
  `docs/DEPLOY.md` (or CI comments) mapping each gate to where it runs.

## Q7 — Modularization & reusability (second-pass findings)

Complements Q1/Q4 (which already unify the controller, session model, save path and motion
hook). These are the remaining boundary/reuse gaps found on a module-focused pass.

- [x] **7.1 One editor-screen shell.** *(Done: `components/editor-screen.tsx` frame +
  `lib/list-ops.ts` helpers; list-ops unit tests fold into 5.4 like the 7.3 frontend
  assertions.)* `stock-screen.tsx` and `task-screen.tsx` duplicate the
  entire editor chrome: `AppScreen` with `BackButton` + add/edit-conditional title + the
  same Cancel text button, the same `w-full shadow-accent` footer save `Button` (disabled
  until valid), the same `CapacityWarning` block, and the same save-then-`navigate("/")`
  tail. Extract an `EditorScreen` frame component (props: title, saveLabel, canSave, onSave,
  capacity slot, children); the screens keep only their composer (search / textarea +
  calendar) and save logic. Also move the hand-rolled list mutations (replace-at-index in
  both screens, filter-out in edit-screen) into pure, unit-tested helpers in
  `src/lib/list-ops.ts`. Acceptance: Cancel/footer/capacity markup exists in exactly one
  place; both screens visually identical; helpers covered by the 5.4 suite.
- [x] **7.2 One clock seam.** `MarketService` takes an injected clock callable (the testable
  pattern), but `Pipeline.render_board`, `Scheduler._now` and `app._board_html` each call
  `datetime.now(...)` directly — so pipeline/board tests can't control time, and scheduler
  tests monkeypatch a module global (`sched_mod.next_tick`) instead. Thread a single
  `Clock = Callable[[], datetime]` through the Q1.1 controller (and give `Scheduler` one):
  no `datetime.now()` anywhere outside the composition root in `main.py`. Acceptance: the
  grep for `datetime.now` in `server/` hits only `main.py`; scheduler/pipeline tests use a
  fake clock with no monkeypatching.
- [x] **7.3 Tie the board vocabulary across the language boundary.** *(Done: server
  `test_board_vocabulary_matches_editor_formats` + `docs/EDITOR_UI.md` §7 table + DuePill
  day-padding fixed to match `%b %d`; frontend mirror assertions in the 5.4 suite —
  `change-chip.test.tsx` pins `▲ 2.22%`/`▼ 0.51%`, `due-pill.test.tsx` pins `MAR 04`/`MAR 24`
  and the `—` no-date form.)* The board (Python:
  `_change_str`, `_due_str`, `_clock_str` in `board.py`) and the editor (TS: `change-chip.tsx`,
  `due-pill.tsx`) independently render the *same* visual vocabulary — `▲/▼ 2.22%`, `MAR 24`,
  `15:52` vs `3:52 PM`, `NO DATA` — with no shared spec and no test asserting they agree.
  (The two SVG sparkline builders are intentionally separate engines; the vocabulary is not.)
  Add: server tests asserting the board HTML for a fixture doc contains the exact chip/date/
  clock strings; frontend tests (in the 5.4 suite) asserting `ChangeChip`/`DuePill` produce
  the identical formats; a short "board vocabulary" table in `docs/EDITOR_UI.md` naming both
  implementations. Acceptance: changing one side's format without the other fails a test.
- [x] **7.4 `StaticProvider` re-declares the search contract.** `_SearchFixture` in
  `server/market/static.py` is a field-for-field copy of the `SearchHit` model — parse the
  directory fixture directly into `SearchHit`. Acceptance: one type; fixtures unchanged.

## Housekeeping (fold into whichever item touches the file)

- `AGENTS.md` still says "**Current phase: requirements**" — stale since M0 landed. Update
  when Q1 lands (doc-sync rule).
- `docs/ARCH_DESIGN.md` §4.2 describes `ChromiumRenderer` as the fallback — keep accurate
  after 2.1.

---

## Open hardware item (from M7)

- [ ] **7.4 On-Pi acceptance checklist** (`docs/ON_PI_CHECKLIST.md`) — every line checked on
  real hardware: panel refresh at 800×480, 60 s cadence with render in the loop, RSS
  headroom, SD write spot-check, clean-shutdown clear, phone PWA install/edit/push, market
  freeze.