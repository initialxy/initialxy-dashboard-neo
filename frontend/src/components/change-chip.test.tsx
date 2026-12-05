import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ChangeChip } from "@/components/change-chip";

// Q7.3 mirror: the board renders the same change-chip vocabulary
// (server/tests/test_render.py pins the board side; docs/EDITOR_UI.md §7
// tabulates both). Changing the format here must fail alongside the board.
describe("ChangeChip", () => {
  it("renders the up format ▲ N.NN%", () => {
    render(<ChangeChip percent={2.22} />);
    expect(screen.getByText("▲ 2.22%")).toBeDefined();
  });

  it("renders the down format ▼ N.NN% (absolute value)", () => {
    render(<ChangeChip percent={-0.51} />);
    expect(screen.getByText("▼ 0.51%")).toBeDefined();
  });

  it("zero is up", () => {
    render(<ChangeChip percent={0} />);
    expect(screen.getByText("▲ 0.00%")).toBeDefined();
  });
});
