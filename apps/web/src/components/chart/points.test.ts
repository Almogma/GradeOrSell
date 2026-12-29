import { describe, expect, it } from "vitest";
import { after, lines, nearest, valueAt } from "./points";

const day = (number: number) => Date.UTC(2026, 0, number);
const point = (number: number, amount: string | null) => ({
  observed_at: new Date(day(number)).toISOString(),
  amount,
});

describe("price history", () => {
  const parts = lines([point(1, "5"), point(3, "7"), point(5, null), point(8, "6")], day(10));

  it("ends at the present and breaks where there was no price", () => {
    expect(parts).toEqual([
      [
        { at: day(1), amount: 5 },
        { at: day(3), amount: 7 },
        { at: day(5), amount: 7 },
      ],
      [
        { at: day(8), amount: 6 },
        { at: day(10), amount: 6 },
      ],
    ]);
  });

  it("can start later, with the price that was valid then", () => {
    expect(after(parts, day(4))).toEqual([
      [
        { at: day(4), amount: 7 },
        { at: day(5), amount: 7 },
      ],
      parts[1],
    ]);
    expect(after(parts, day(6))).toEqual([parts[1]]);
  });

  it("reads the price that was valid at a moment", () => {
    expect(valueAt(parts, day(2))).toBe(5);
    expect(valueAt(parts, day(4))).toBe(7);
    expect(valueAt(parts, day(6))).toBeUndefined();
    expect(valueAt(parts, day(9))).toBe(6);
  });
});

it("the nearest point", () => {
  expect(nearest([1, 5, 9], (value) => Math.abs(value - 6))).toBe(5);
  expect(nearest([], () => 0)).toBeUndefined();
});
