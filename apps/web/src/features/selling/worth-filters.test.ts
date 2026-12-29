import { describe, expect, it } from "vitest";
import { noFilters, parseFilters, toAddress, toQuery } from "./worth-filters";

describe("the filters of what to sell", () => {
  it("come back from the address as they went in", () => {
    const filters = { ...noFilters, q: "Luffy & co", state: "check", least: "25", page: 3 };
    const address = toAddress(parseFilters(new URLSearchParams(filters as never)));
    expect(parseFilters(new URLSearchParams(address.split("?")[1]))).toEqual(filters);
    expect(toAddress(noFilters)).toBe("/worth-selling");
  });

  it("ignore what is not a choice", () => {
    const odd = new URLSearchParams("state=all&least=-3&sort=name&page=0");
    expect(parseFilters(odd)).toEqual(noFilters);
  });

  it("ask only for what was chosen", () => {
    expect(toQuery({ ...noFilters, least: "10", page: 2 })).toEqual({
      sort: "net",
      limit: 25,
      offset: 25,
      min_net: "10",
    });
  });
});
