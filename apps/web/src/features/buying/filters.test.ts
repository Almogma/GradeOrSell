import { describe, expect, it } from "vitest";
import { noFilters, parseFilters, toAddress, toQuery } from "./filters";

describe("the filters of what to buy", () => {
  it("come back from the address as they went in", () => {
    const filters = {
      ...noFilters,
      q: "Luffy & co",
      gain: 225,
      kind: "average",
      share: "0.5",
      page: 3,
    };
    const address = toAddress(parseFilters(new URLSearchParams(filters as never)));
    expect(parseFilters(new URLSearchParams(address.split("?")[1]))).toEqual(filters);
    expect(toAddress(noFilters)).toBe("/worth-buying");
  });

  it("ignore what is not a choice", () => {
    const odd = new URLSearchParams("kind=all&share=7&gain=-1&sort=name&page=0");
    expect(parseFilters(odd)).toEqual(noFilters);
  });

  it("send the assumptions with every request", () => {
    expect(toQuery({ ...noFilters, budget: "50", page: 2 })).toEqual({
      sort: "average",
      share_of_rate: "0.6",
      least_gain: "0.5",
      limit: 25,
      offset: 25,
      max_price: "50",
    });
  });
});
