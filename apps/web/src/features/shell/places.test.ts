import { describe, expect, it } from "vitest";
import { groups, isCurrent, thumbPlaces } from "./places";

const places = groups.flatMap((group) => [...group.places]);
const current = (path: string) =>
  places.filter((place) => isCurrent(place, path)).map(({ label }) => label);

describe("isCurrent", () => {
  it("marks the page and what lies below it", () => {
    expect(current("/cards")).toEqual(["cards"]);
    expect(current("/cards/1")).toEqual(["cards"]);
    expect(current("/import/sales")).toEqual(["import"]);
  });

  it("marks the first page only on itself", () => {
    expect(current("/")).toEqual(["overview"]);
    expect(current("/alerts")).toEqual([]);
  });

  it("knows the pages whose address starts differently", () => {
    expect(current("/games/pokemon/set")).toEqual(["cards"]);
    expect(current("/graded-sales")).toEqual(["gradedPrices"]);
  });

  it("does not take a longer name for the same page", () => {
    expect(current("/scanner")).toEqual([]);
  });
});

it("keeps the four most used pages within reach of a thumb", () => {
  expect(thumbPlaces.map(({ href }) => href)).toEqual(["/", "/cards", "/worth-grading", "/scan"]);
});
