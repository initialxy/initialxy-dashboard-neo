import { describe, expect, it } from "vitest";

import { todayISO } from "@/lib/date";

describe("todayISO", () => {
  it("is ISO-shaped (YYYY-MM-DD)", () => {
    expect(todayISO()).toMatch(/^\d{4}-\d{2}-\d{2}$/);
  });

  it("is the phone-local calendar date, not UTC", () => {
    const now = new Date();
    const expected = `${String(now.getFullYear())}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
    expect(todayISO()).toBe(expected);
  });
});
