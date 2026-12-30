import { describe, expect, it } from "vitest";
import type { Opportunity } from "./queries";
import { rawOrGraded, reasonsAgainst, reasonsFor } from "./reasons";

const card = {
  parts: { offers: 95, breadth: 70, character: 50, comparables: 99 },
  unknown: [],
  month_change: "0.01",
  pay: "60",
  cost: "65",
  graded: null,
  sales: null,
} as unknown as Opportunity;
const graded = (average: string | null, caution: string | null = null) =>
  ({ ...card, graded: { average, caution } }) as unknown as Opportunity;

describe("why a card is on the list", () => {
  it("names the strongest parts first, and none that is not known", () => {
    expect(reasonsFor(card)).toEqual(["comparables", "offers", "breadth"]);
    expect(reasonsFor({ ...card, unknown: ["comparables"] })).toEqual(["offers", "breadth"]);
  });

  it("says what speaks against it, too", () => {
    expect(reasonsAgainst(card)).toEqual([]);
    const weak = {
      ...card,
      parts: { offers: 10, breadth: 90, character: 39, comparables: 50 },
      unknown: ["comparables" as const],
      month_change: "-0.08",
      cost: "82.6",
      pay: "65",
    };
    expect(reasonsAgainst(weak)).toEqual(["falling", "crowded", "character", "unknown", "taxed"]);
    const unsold = { quarter: 0, pace: "hardly", recent: 0, before: 0 } as const;
    expect(reasonsAgainst({ ...card, sales: unsold })).toEqual(["unsold"]);
    expect(reasonsAgainst({ ...card, sales: { ...unsold, quarter: 1, pace: "seldom" } })).toEqual(
      [],
    );
    expect(reasonsAgainst(graded("-3"))).toEqual(["grading_loses"]);
  });

  it("advises to grade only with sure prices that pay on average", () => {
    expect(rawOrGraded(card)).toBe("unknown");
    expect(rawOrGraded(graded(null, "estimate"))).toBe("unknown");
    expect(rawOrGraded(graded("20", "unsure"))).toBe("unsure");
    expect(rawOrGraded(graded("20"))).toBe("grade");
    expect(rawOrGraded(graded("-20"))).toBe("raw");
  });
});
