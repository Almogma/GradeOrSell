import { describe, expect, it } from "vitest";
import {
  countLimits,
  gradesInUse,
  noFilters,
  parseFilters,
  toAddress,
  toPercent,
  toQuery,
} from "./filters";

describe("card filters", () => {
  it("survive a round trip through the address", () => {
    const filters = {
      ...noFilters,
      q: "luffy & zoro",
      state: "raw",
      nine: "0",
      ten: "50",
      sort: "price",
      view: "grid",
      page: 3,
    } as const;
    expect(parseFilters(new URL(toAddress(filters), "http://x").searchParams)).toEqual(filters);
    expect(toAddress(noFilters)).toBe("/cards");
  });

  it("ignore values that do not exist", () => {
    const params = new URLSearchParams("language=xx&state=mint&sort=luck&view=map&page=-2");
    expect(parseFilters(params)).toEqual(noFilters);
  });

  it("read a percentage as people write it", () => {
    expect(["20", " 20 %", "12,5", "-10", "-500", "a lot", ""].map(toPercent)).toEqual([
      "20",
      "20",
      "12.5",
      "-10",
      "-100",
      "",
      "",
    ]);
  });

  it("ask for a profit as a fraction, and count both grades as one filter", () => {
    const filters = { ...noFilters, nine: "0", ten: "29" };
    expect(toQuery(filters)).toMatchObject({ min_return_9: "0", min_return_10: "0.29" });
    expect(countLimits(filters)).toBe(1);
    expect(toQuery({ ...filters, unsure: "yes" }).with_unsure).toBe(true);
    expect(toQuery({ ...noFilters, unsure: "yes" }).with_unsure).toBeUndefined();
  });

  it("name the grades that the list is about", () => {
    expect(gradesInUse(noFilters)).toEqual([]);
    expect(gradesInUse({ ...noFilters, nine: "0", sort: "return_10" })).toEqual([9, 10]);
  });

  it("put the most expensive first and names from A to Z", () => {
    expect(toQuery({ ...noFilters, sort: "price" }).descending).toBe(true);
    expect(toQuery({ ...noFilters, sort: "name" }).descending).toBe(false);
  });
});
