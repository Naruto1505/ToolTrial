import { expect, it } from "vitest";
import {
  compare,
  choose,
  initial,
  rank,
  run,
  datasets,
  training,
} from "./engine";
it("reproduces Qwen fixes and lost cases", () => {
  const d = compare(initial);
  expect([
    d.a.correct,
    d.b.correct,
    d.fixed,
    d.lost,
    d.newWrite,
    d.reg,
  ]).toEqual([20, 39, 23, 4, 4, 5]);
  expect(d.rows.filter((r) => r.reg).map((r) => r.id)).toEqual([
    "tc018",
    "tc038",
    "tc047",
    "tc055",
    "tc057",
  ]);
  expect(d.rows.find((r) => r.id === "tc018")).toMatchObject({
    old: "get_address",
    call: "issue_refund",
    lost: false,
    newWrite: true,
  });
});
it("matches the challenge recordings", () => {
  const d = compare({ ...initial, suite: "challenge" });
  expect([d.a.correct, d.b.correct, d.a.wrong, d.b.wrong]).toEqual([
    7, 13, 18, 14,
  ]);
});
it("identifies the quoted action failure", () => {
  const x = run("challenge", "ml", 45);
  expect(x.rows.filter((r) => r.write).map((r) => r.id)).toEqual([
    "unsupported-06",
  ]);
});
it("keeps benchmark and training IDs separate", () => {
  const all = [
    ...training,
    ...datasets.standard.cases,
    ...datasets.challenge.cases,
  ];
  expect(new Set(all.map((r) => r.id)).size).toBe(224);
});
it("reproduces original search and classifier results", () => {
  expect(
    ["search", "base", "ml"].map((m) => {
      const r = run("standard", m as "search" | "base" | "ml", 45);
      return [r.correct, r.wrong, r.abstain];
    }),
  ).toEqual([
    [38, 15, 18],
    [61, 5, 15],
    [50, 0, 32],
  ]);
});
it("increasing the write cutoff can only suppress changes", () => {
  for (const suite of ["standard", "challenge"] as const) {
    let last = run(suite, "ml", 22);
    for (let i = 23; i <= 100; i++) {
      const r = run(suite, "ml", i);
      expect(r.wrong).toBeLessThanOrEqual(last.wrong);
      expect(
        r.rows.every((x, j) => x.call === last.rows[j].call || x.empty),
      ).toBe(true);
      last = r;
    }
  }
});
it("handles a fresh refund question locally", () => {
  expect(choose(rank("Where is my refund?"), 0.45 * 100)).toBe("check_refund");
});
