import { describe, expect, it } from "vitest";
import { nextFrom, noFilters, parseFilters, previousFrom, toAddress } from "./filters";

describe("the filters in the address", () => {
  it("survive the way there and back", () => {
    const filters = { ...noFilters, q: "nami", game: "one-piece", state: "raw", from: 25 } as const;
    const address = toAddress(filters);
    expect(parseFilters(new URLSearchParams(address.split("?")[1]))).toEqual(filters);
    expect(toAddress(noFilters)).toBe("/purchase-prices");
  });

  it("ignore what is not valid", () => {
    expect(parseFilters(new URLSearchParams("from=-3&state=old"))).toEqual(noFilters);
  });
});

describe("the next lines", () => {
  it("skip none when some were filled in", () => {
    expect(nextFrom(0, 25, 0)).toBe(25);
    expect(nextFrom(25, 25, 10)).toBe(40);
    expect(nextFrom(0, 25, 25)).toBe(0);
    expect(previousFrom(10)).toBe(0);
  });
});
