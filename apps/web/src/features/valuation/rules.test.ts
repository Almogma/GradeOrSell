import { describe, expect, it } from "vitest";
import type { GradedPriceRow } from "@/lib/api/client";
import { holding, options } from "./rules";

const grade = (name: string, value: string | null, versus_raw: string | null, doubts = 0) => ({
  grade: name,
  value,
  versus_raw,
  confidence: { level: "high", doubts: doubts ? ["few_sales"] : [] },
});
const row = (prices: unknown[], raw_net: string | null = "87") =>
  ({ company: "PSA", raw_value: "100", raw_net, prices }) as GradedPriceRow;

describe("options", () => {
  it("are always RAW, 9 and 10, with what is left after all costs", () => {
    const found = options(row([grade("10", "410", "239.7"), grade("9", "90", "-40")]));
    expect(found.map(({ name, gross, net }) => [name, gross, net])).toEqual([
      ["RAW", 100, 87],
      ["PSA 9", 90, 47],
      ["PSA 10", 410, 326.7],
    ]);
  });

  it("say nothing about a gain at a doubtful price, and do not hide a loss", () => {
    const [, nine, ten] = options(row([grade("10", "410", "239", 1), grade("9", "90", "-40", 1)]));
    expect(ten).toMatchObject({ net: null, isDoubtful: true });
    expect(nine).toMatchObject({ net: 47, isDoubtful: false });
  });

  it("keep unknown apart from nothing", () => {
    const [raw, nine] = options(row([grade("10", null, null), grade("9", "90", null)], null));
    expect(raw?.net).toBeNull();
    expect(nine).toMatchObject({ gross: 90, net: null, isDoubtful: false });
  });
});

describe("holding", () => {
  const copy = { price: "40", expenses: "10", currency: "USD" } as const;
  const worth = { amount: "75", currency: "USD" };

  it("sets the value against the price and the expenses", () => {
    expect(holding(copy, worth)).toEqual({ paid: 50, change: 25, rate: 0.5 });
  });

  it("knows that a gift cost nothing, and gives no rate of that", () => {
    expect(holding({ ...copy, price: "0", expenses: null }, worth)).toEqual({
      paid: 0,
      change: 75,
      rate: undefined,
    });
  });

  it("says nothing about a cost that is not known, or of another currency", () => {
    expect(holding({ ...copy, price: null }, worth)).toEqual({});
    expect(holding(copy, { amount: "75", currency: "EUR" })).toEqual({ paid: 50 });
    expect(holding(copy, { amount: undefined, currency: undefined })).toEqual({ paid: 50 });
  });
});
