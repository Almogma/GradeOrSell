import { expect, it } from "vitest";
import { assignColumn } from "./fields";

it("uses each column and each field once", () => {
  const mapping = { name: 0, number: 1 };
  expect(assignColumn(mapping, 1, "name")).toEqual({ name: 1 });
  expect(assignColumn(mapping, 2, "rarity")).toEqual({ name: 0, number: 1, rarity: 2 });
  expect(assignColumn(mapping, 0, "")).toEqual({ number: 1 });
});
