import { describe, expect, it } from "vitest";

import { appendItem, removeAt, removeWhere, replaceAt, replaceWhere } from "@/lib/list-ops";

describe("list-ops", () => {
  it("appendItem adds at the end without mutating", () => {
    const items = ["a"];
    expect(appendItem(items, "b")).toEqual(["a", "b"]);
    expect(items).toEqual(["a"]);
  });

  it("replaceAt swaps in place, preserving order (FR-12)", () => {
    expect(replaceAt(["a", "b", "c"], 1, "B")).toEqual(["a", "B", "c"]);
  });

  it("replaceWhere swaps every match", () => {
    const items = [{ id: 1 }, { id: 2 }, { id: 1 }];
    expect(replaceWhere(items, (x) => x.id === 1, { id: 9 })).toEqual([
      { id: 9 },
      { id: 2 },
      { id: 9 },
    ]);
  });

  it("removeWhere drops every match — the edit-screen deletes", () => {
    expect(removeWhere(["a", "b", "a"], (x) => x === "a")).toEqual(["b"]);
  });

  it("removeAt drops by position (tasks have no ids)", () => {
    expect(removeAt(["a", "b", "c"], 1)).toEqual(["a", "c"]);
  });
});
