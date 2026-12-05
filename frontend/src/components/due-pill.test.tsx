import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { DuePill } from "@/components/due-pill";

// Q7.3 mirror: the board renders `%b %d` day chips (server/tests/
// test_render.py pins the board side; docs/EDITOR_UI.md §7 tabulates both).
// Zero-padded day ("MAR 04") is the shared format — this locks the editor side.
describe("DuePill", () => {
  it("formats a date as UPPERCASE month + zero-padded day", () => {
    render(<DuePill due="2025-03-04" todayISO="2025-03-24" />);
    expect(screen.getByText("MAR 04")).toBeDefined();
  });

  it("renders today, overdue and future with the same label shape", () => {
    render(<DuePill due="2025-03-24" todayISO="2025-03-24" />);
    expect(screen.getByText("MAR 24")).toBeDefined();
  });

  it("overdue", () => {
    render(<DuePill due="2025-03-23" todayISO="2025-03-24" />);
    expect(screen.getByText("MAR 23")).toBeDefined();
  });

  it("future", () => {
    render(<DuePill due="2025-03-25" todayISO="2025-03-24" />);
    expect(screen.getByText("MAR 25")).toBeDefined();
  });

  it("no date renders the em dash", () => {
    render(<DuePill due={null} todayISO="2025-03-24" />);
    expect(screen.getByText("—")).toBeDefined();
  });
});
