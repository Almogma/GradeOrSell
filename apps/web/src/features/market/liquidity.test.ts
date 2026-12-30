import { expect, test } from "vitest";
import type { Sales } from "@/lib/api/client";
import { liquidity } from "./liquidity";

const now = Date.parse("2026-12-29");
const sale = (sold_on: string, amount: string, currency = "USD") => ({ sold_on, amount, currency });
const known = (last_quarter: number, items: object[]) =>
  ({ summaries: [{ last_quarter }], items }) as unknown as Sales;

test("counts and adds only the last 90 days, in one currency", () => {
  const found = liquidity(
    known(3, [
      sale("2026-12-20", "100"),
      sale("2026-12-01", "50.5"),
      sale("2026-11-30", "400", "ILS"),
      sale("2026-01-01", "900"),
    ]),
    [],
    now,
  );
  expect(found).toEqual({
    level: "low",
    count: 3,
    source: undefined,
    volume: 150.5,
    currency: "USD",
    newest: "2026-12-20",
  });
});

test("no known sale is not a low number of sales", () => {
  expect(liquidity(known(0, []), [], now)).toMatchObject({ level: "none", count: 0 });
});

test("without single sales the medians of a source say how many there were", () => {
  const medians = [
    { sales: 9, days: 30, source: "oneprice" },
    { sales: 4, days: 180, source: "oneprice" },
  ];
  const expected = { level: "medium", count: 9, source: "oneprice", newest: undefined };
  expect(liquidity(known(0, []), medians, now)).toMatchObject(expected);
  expect(liquidity(known(2, []), medians, now)).toMatchObject({ count: 2, source: undefined });
});
