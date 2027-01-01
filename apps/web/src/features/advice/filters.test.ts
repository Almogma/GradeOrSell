import { describe, expect, it } from "vitest";
import { amount, noFilters, parseFilters, toAddress, toQuery } from "./filters";

describe("advice filters", () => {
  it("survive a round trip through the address", () => {
    const filters = { ...noFilters, category: "grade", min_gain: "20.5", page: 2 } as const;
    expect(parseFilters(new URL(toAddress(filters), "http://x").searchParams)).toEqual(filters);
    expect(toAddress(noFilters)).toBe("/opportunities");
  });

  it("ignore values that the API would refuse", () => {
    const params = new URLSearchParams("category=buy&sort=luck&min_gain=-5&max_loss=lots&page=x");
    expect(parseFilters(params)).toEqual(noFilters);
  });

  it("read a comma before three digits as thousands", () => {
    expect([amount("1,200"), amount("12,5"), amount("1,2,3")]).toEqual(["1200", "12.5", ""]);
  });

  it("send only what is chosen", () => {
    expect(toQuery({ ...noFilters, page: 3 })).toEqual({ sort: "score", limit: 50, offset: 100 });
    expect(toQuery({ ...noFilters, min_return: "12.5", max_cost: "40" })).toMatchObject({
      min_return: "0.125",
      max_cost: "40",
    });
  });
});
