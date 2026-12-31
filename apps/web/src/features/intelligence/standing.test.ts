import { describe, expect, it } from "vitest";
import { daysLate, largest, reasonsOf, scoresOf } from "./standing";

describe("what stands beside a card", () => {
  it("says a reason once, though it closed two gates", () => {
    expect(
      reasonsOf([
        { gate: "price", reason: "no_sales" },
        { gate: "fresh", reason: "no_sales" },
        { gate: "confidence", reason: "low_confidence" },
      ]),
    ).toEqual(["no_sales", "low_confidence"]);
  });

  it("leaves out the mark that a pause holds back", () => {
    expect(scoresOf({ scores: { liquidity: "low", market_heat: "unknown" } })).toEqual([
      "market_heat",
      "liquidity",
    ]);
  });

  it("begins with the largest count", () => {
    expect(largest({ young: 3, price: 900, no_offer: 3 })).toEqual([
      ["price", 900],
      ["no_offer", 3],
      ["young", 3],
    ]);
  });

  it("calls prices late from the third day on", () => {
    const now = Date.parse("2026-12-31T20:00:00Z");
    expect(daysLate("2026-12-31", now)).toBeNull();
    expect(daysLate("2026-12-29", now)).toBeNull();
    expect(daysLate("2026-12-28", now)).toBe(3);
    expect(daysLate(null, now)).toBeNull();
  });
});
