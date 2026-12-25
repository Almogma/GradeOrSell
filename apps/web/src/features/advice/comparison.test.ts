import { expect, test } from "vitest";
import { best, comparedIds, compareAddress } from "./comparison";

test("the cards survive the address, without repeats and at most four", () => {
  const read = (ids: string[]) =>
    comparedIds(new URL(compareAddress(ids), "http://x").searchParams);
  expect(read(["a", "b", "a"])).toEqual(["a", "b"]);
  expect(read(["a", "b", "c", "d", "e"])).toEqual(["a", "b", "c", "d"]);
});

test("the best number is marked only when there is a choice", () => {
  expect(best([1, 3, null, 3], true)).toEqual(new Set([1, 3]));
  expect(best([1, 3], false)).toEqual(new Set([0]));
  expect(best([2, 2], true)).toEqual(new Set());
  expect(best([2, null], true)).toEqual(new Set());
});
