import { describe, expect, it } from "vitest";
import {
  changeOf,
  gemRate,
  gradedSeries,
  gradePlates,
  inPeriod,
  populationSeries,
} from "./series";
import { readings, type Series } from "@/components/chart/points";

const day = (text: string) => Date.parse(text);
const now = day("2026-12-29");
const raw: Series = {
  name: "RAW",
  tone: "raw",
  look: "steps",
  parts: [
    [
      { at: day("2026-01-01"), amount: 10 },
      { at: day("2026-12-20"), amount: 15 },
      { at: now, amount: 15 },
    ],
  ],
};
const sale = (grade: string, amount: string, sold_on: string, currency = "USD") =>
  ({ grading_company: "PSA", grade, amount, sold_on, currency }) as never;

describe("a period", () => {
  it("starts a price with what was valid then", () => {
    const { series, start } = inPeriod([raw], "1M", now);
    expect(series[0]?.parts[0]?.[0]).toEqual({ at: start, amount: 10 });
    expect(changeOf(series[0]!)).toEqual({ amount: 5, rate: 0.5 });
  });

  it("does not carry an older sale into it", () => {
    const { series } = gradedSeries({ items: [sale("10", "400", "2026-01-05")] });
    expect(inPeriod(series, "1M", now).series[0]?.parts.flat()).toEqual([]);
    expect(inPeriod(series, "MAX", now).start).toBe(day("2026-01-05"));
  });
});

describe("graded sales", () => {
  const items = [
    sale("10", "420", "2026-12-20"),
    sale("10", "400", "2026-12-01"),
    sale("9", "90", "2026-12-10"),
    sale("10", "1500", "2026-12-15", "ILS"),
    sale("8", "50", "2026-12-15"),
  ];

  it("keeps to the usual currency and to the top grades, oldest first", () => {
    const { series, currency } = gradedSeries({ items });
    expect(currency).toBe("USD");
    expect(series.map(({ name, parts }) => [name, parts.flat().map((one) => one.amount)])).toEqual([
      ["PSA 10", [400, 420]],
      ["PSA 9", [90]],
    ]);
  });

  it("reads the sale next to a moment", () => {
    const [found] = readings(gradedSeries({ items }).series, day("2026-12-11"));
    expect(found?.point.amount).toBe(90);
  });
});

describe("the population", () => {
  const days = [
    { day: "2026-12-28", ten: 80, nine: 15, total: 98 },
    { day: "2026-12-29", ten: 85, nine: 15, total: 100 },
  ];

  it("has a line for each top grade, and the share of the best one", () => {
    const [ten, nine] = populationSeries({ days });
    expect(ten?.parts.flat().map(({ amount }) => amount)).toEqual([80, 85]);
    expect(nine?.parts.flat().map(({ amount }) => amount)).toEqual([15, 15]);
    expect(gemRate({ days })).toMatchObject({ rate: 0.85, total: 100 });
    expect(gemRate({ days: [] })).toBeUndefined();
  });

  it("tells what was never given from what is not known", () => {
    const prices = new Map([["10", { amount: "400", currency: "USD" }]]);
    expect(gradePlates([], prices)).toEqual([
      { grade: "10", price: { amount: "400", currency: "USD" }, count: undefined },
      { grade: "9", price: undefined, count: undefined },
    ]);
    const known = gradePlates(
      [
        { grade: "10", count: 3 },
        { grade: "8", count: 1 },
      ],
      prices,
    );
    expect(known.map(({ grade, count }) => [grade, count])).toEqual([
      ["10", 3],
      ["9", 0],
      ["8", 1],
    ]);
  });
});
