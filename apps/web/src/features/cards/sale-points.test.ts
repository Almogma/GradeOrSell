import { expect, test } from "vitest";
import type { Sales } from "@/lib/api/client";
import { chartGroups, nearest } from "./sale-points";

const psa10 = { grading_company: "PSA", grade: "10", condition: null, currency: "USD" } as const;
const raw = {
  grading_company: null,
  grade: null,
  condition: "near_mint",
  currency: "USD",
} as const;

const sale = (id: string, group: typeof psa10 | typeof raw, sold_on: string) =>
  ({ id, ...group, sold_on, amount: "12.5", is_unusual: false }) as Sales["items"][number];

test("only groups with enough sales, each from the oldest", () => {
  const found = chartGroups({
    items: [
      sale("c", psa10, "2026-03-01"),
      sale("x", raw, "2026-02-15"),
      sale("b", psa10, "2026-02-01"),
      sale("a", psa10, "2026-01-01"),
    ],
    summaries: [raw, psa10] as unknown as Sales["summaries"],
  });
  expect(found.map(({ points }) => points.map(({ id }) => id))).toEqual([["a", "b", "c"]]);
});

test("the nearest point", () => {
  expect(nearest([1, 5, 9], (value) => Math.abs(value - 6))).toBe(5);
  expect(nearest([], () => 0)).toBeUndefined();
});
