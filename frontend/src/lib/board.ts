// Board capacity facts shared by the editor screens (Q4.4). The board
// renderer slices at the same limits (`server/render/board.py`:
// MAX_STOCKS/MAX_TASKS) — the drift guard is a server test that reads this
// file (server/tests/test_render.py::test_capacity_matches_frontend), so
// changing a number here without the board (or vice versa) fails a gate.
export const MAX_STOCKS = 4;
export const MAX_TASKS = 6;
