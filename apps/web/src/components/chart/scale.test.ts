import { describe, expect, it } from "vitest";
import { dayTicks, domainOf, niceTicks } from "./scale";

const DAY = 24 * 60 * 60 * 1000;

describe("niceTicks", () => {
  it("gives round numbers inside the ends", () => {
    expect(niceTicks(3, 97)).toEqual([25, 50, 75]);
    expect(niceTicks(0, 0.42)).toEqual([0, 0.2, 0.4]);
    expect(niceTicks(1180, 1420)).toEqual([1200, 1300, 1400]);
  });

  it("gives one line for one value", () => {
    expect(niceTicks(5, 5)).toEqual([5]);
  });
});

describe("domainOf", () => {
  it("leaves room around the values", () => {
    expect(domainOf([100, 200])).toEqual([90, 210]);
  });

  it("does not go below zero for prices", () => {
    expect(domainOf([1, 101])[0]).toBe(0);
  });

  it("has a height for a price that never moved", () => {
    expect(domainOf([50, 50])).toEqual([45, 55]);
  });
});

describe("dayTicks", () => {
  it("has no more than there is room for, all inside", () => {
    const ticks = dayTicks(0, 90 * DAY, 5);
    expect(ticks).toHaveLength(5);
    expect(ticks.every((at) => at % DAY === 0 && at <= 90 * DAY)).toBe(true);
  });

  it("has none within a day", () => {
    expect(dayTicks(0, DAY / 2, 5)).toEqual([]);
  });
});
