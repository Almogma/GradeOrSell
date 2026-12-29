import { describe, expect, it } from "vitest";
import { noFilters, parseFilters, toAddress, toQuery } from "./price-filters";

describe("the filters of the graded prices", () => {
  it("come back from the address as they went in", () => {
    const filters = { q: "Luffy & co", game: "pokemon", state: "pays", sort: "value", page: 3 };
    const address = toAddress(parseFilters(new URLSearchParams(filters as never)));
    expect(parseFilters(new URLSearchParams(address.split("?")[1]))).toEqual(filters);
    expect(toAddress(noFilters)).toBe("/graded-prices");
  });

  it("ignore what is not a choice", () => {
    const odd = new URLSearchParams("state=all&sort=name&page=-1");
    expect(parseFilters(odd)).toEqual(noFilters);
  });

  it("ask only for what was chosen", () => {
    expect(toQuery({ ...noFilters, page: 2 })).toEqual({ sort: "gain", limit: 25, offset: 25 });
  });
});
