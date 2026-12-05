import type { Location } from "react-router-dom";

import { describe, expect, it } from "vitest";

import { nextEntries } from "@/components/screen-stack";
import type { ScreenEntry } from "@/components/screen-stack";

function loc(pathname: string, key: string): Location {
  return { pathname, key, search: "", hash: "", state: null };
}

function entry(pathname: string, key: string): ScreenEntry {
  return { key, location: loc(pathname, key), entering: false, exiting: false };
}

describe("nextEntries (screen-stack classification)", () => {
  it("push: adds the new screen, marked entering", () => {
    const prev = [entry("/", "k1")];
    const next = nextEntries(prev, loc("/task/new", "k2"));
    expect(next).toHaveLength(2);
    expect(next[1]).toMatchObject({ key: "k2", entering: true, exiting: false });
    expect(next[0]?.key).toBe("k1");
  });

  it("push: prunes the stack to the previous screen beneath (iOS-style)", () => {
    const prev = [entry("/", "k1"), entry("/stock", "k2"), entry("/task", "k3")];
    const next = nextEntries(prev, loc("/settings", "k4"));
    expect(next.map((e) => e.key)).toEqual(["k3", "k4"]);
  });

  it("pop by key: layers above the target exit", () => {
    const prev = [entry("/", "k1"), entry("/task", "k2")];
    const next = nextEntries(prev, loc("/", "k1"));
    expect(next).toHaveLength(2);
    expect(next[0]).toMatchObject({ exiting: false });
    expect(next[1]).toMatchObject({ exiting: true });
  });

  it("top layer: unchanged (same array — no re-render churn)", () => {
    const prev = [entry("/", "k1")];
    expect(nextEntries(prev, loc("/", "k1"))).toBe(prev);
  });

  it("push onto an existing pathname behaves as a pop to it (save → home)", () => {
    // a genuine PUSH (new key) whose pathname is already in the stack —
    // save → navigate("/") must feel like going back, not stacking a third "/"
    const prev = [entry("/", "k1"), entry("/task", "k2"), entry("/settings", "k3")];
    const next = nextEntries(prev, loc("/", "k4"));
    expect(next).toHaveLength(3);
    expect(next[1]).toMatchObject({ exiting: true });
    expect(next[2]).toMatchObject({ exiting: true });
    expect(next[0]).toMatchObject({ exiting: false });
  });
});
