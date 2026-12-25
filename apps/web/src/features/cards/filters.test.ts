import { describe, expect, it } from "vitest";
import { noFilters, parseFilters, toAddress, toQuery } from "./filters";

describe("card filters", () => {
  it("survive a round trip through the address", () => {
    const filters = {
      ...noFilters,
      q: "luffy & zoro",
      state: "raw",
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

  it("put the most expensive first and names from A to Z", () => {
    expect(toQuery({ ...noFilters, sort: "price" }).descending).toBe(true);
    expect(toQuery({ ...noFilters, sort: "name" }).descending).toBe(false);
  });
});
