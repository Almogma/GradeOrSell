import { expect, test } from "vitest";
import {
  after,
  parseShadow,
  toShadowAddress,
  usualShadow,
  type Performance,
  type StrategyRecord,
} from "./shadow-choices";

const parse = (query: string) => parseShadow(new URLSearchParams(query));

test("the choices survive the address", () => {
  const choices = { budget: 2500, days: 180, strategy: "grading" } as const;
  expect(parse(toShadowAddress(choices).split("?")[1]!)).toEqual(choices);
  expect(toShadowAddress(usualShadow)).toBe("/market-intelligence/shadow");
});

test("what nobody offers becomes the usual choice", () => {
  expect(parse("budget=-5&days=8&strategy=magic")).toEqual(usualShadow);
  expect(parse("budget=2.5")).toEqual(usualShadow);
});

test("a period that has not passed has no numbers", () => {
  const month = { days: 30 } as Performance;
  const record = { performances: [month] } as StrategyRecord;
  expect(after(record, 30)).toBe(month);
  expect(after(record, 90)).toBeNull();
});
