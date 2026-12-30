import { describe, expect, it } from "vitest";
import {
  amountAt,
  budgets,
  parseChoices,
  STEPS,
  stepOf,
  toAddress,
  toQuery,
  usual,
} from "./choices";

describe("the choices of the budget page", () => {
  it("come back from the address as they went in", () => {
    const choices = {
      budget: 137.5,
      risk: "aggressive",
      weeks: "26",
      market: "pokemon-ja",
    } as const;
    const address = toAddress(choices);
    expect(parseChoices(new URLSearchParams(address.split("?")[1]))).toEqual(choices);
    expect(toAddress(usual)).toBe("/market-intelligence");
  });

  it("ignore what is not a choice", () => {
    for (const budget of ["-5", "0", "", "abc", "1e9", "Infinity"])
      expect(parseChoices(new URLSearchParams({ budget, risk: "wild", weeks: "4" }))).toEqual(
        usual,
      );
  });

  it("ask for a game and its language", () => {
    expect(toQuery({ ...usual, market: "one-piece-en" })).toEqual({
      budget: "500",
      risk: "balanced",
      weeks: "52",
      game: "one-piece",
      language: "en",
    });
    expect(toQuery(usual)).not.toHaveProperty("game");
  });
});

describe("the slider", () => {
  it("rises with every step and ends at round amounts", () => {
    const amounts = Array.from({ length: STEPS + 1 }, (_, step) => amountAt(step));
    expect(amounts.at(0)).toBe(10);
    expect(amounts.at(-1)).toBe(10_000);
    expect(amounts).toEqual(amounts.toSorted((one, other) => one - other));
    expect(new Set(amounts).size).toBeGreaterThan(80);
  });

  it("stands near an amount that was chosen otherwise", () => {
    for (const budget of budgets)
      expect(Math.abs(amountAt(stepOf(budget)) / budget - 1)).toBeLessThan(0.06);
    expect(stepOf(1_000_000)).toBe(STEPS);
    expect(stepOf(1)).toBe(0);
  });
});
