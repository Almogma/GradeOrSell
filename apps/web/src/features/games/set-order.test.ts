import { expect, it } from "vitest";
import type { OwnedSet } from "@/lib/api/client";
import { orderSets } from "./set-order";

const set = (name: string, have: number, cards: number | null, copies: number) =>
  ({ name, have, cards, copies }) as OwnedSet;

it("puts a set without a list last when the closest to complete come first", () => {
  const sets = [set("a", 5, null, 9), set("b", 1, 10, 1), set("c", 9, 10, 20)];
  const names = (order: "newest" | "closest" | "copies") =>
    orderSets(sets, order).map(({ name }) => name);
  expect(names("newest")).toEqual(["a", "b", "c"]);
  expect(names("closest")).toEqual(["c", "b", "a"]);
  expect(names("copies")).toEqual(["c", "a", "b"]);
});
