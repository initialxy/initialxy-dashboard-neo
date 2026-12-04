# initialxy-dashboard-neo

Spiritual successor of [`initialxy-dashboard`](https://github.com/initialxy/initialxy-dashboard) —
time, stocks and tasks on an always-on 800×480 1-bit e-ink display (Pi 3), configured from a
phone.

Requirements are settled; the technical design and the editor component plan are written.
Implementation status lives in [`TODO.md`](TODO.md).

## Repository

| Path | What |
|---|---|
| [`TODO.md`](TODO.md) | **Start here for implementation** — the checkable execution plan, milestone by milestone. |
| [`AGENTS.md`](AGENTS.md) | Context for AI coding agents: constraints, design rules, established decisions, working agreements. |
| [`docs/PRD.md`](docs/PRD.md) | Requirements: purpose, FR-1…23, NFR-1…7, component requirements A-1…A-6. The contract. |
| [`docs/ARCH_DESIGN.md`](docs/ARCH_DESIGN.md) | Technical design: stack, component map, render pipeline, API, storage, deploy. |
| [`docs/EDITOR_UI.md`](docs/EDITOR_UI.md) | Editor PWA component architecture: theme tokens, shadcn adoption, composite components. |
| [`ui_design/`](ui_design/) | **Look-&-feel only** — mockups and token specs; never a code base. Start with [`ui_design/index.html`](ui_design/index.html). |