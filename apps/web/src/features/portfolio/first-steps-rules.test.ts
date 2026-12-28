import { describe, expect, it } from "vitest";
import { stepsOf } from "./first-steps-rules";

const nothing = { copies: 0, raw: 0, hasCosts: false, advice: {}, answered: 0 };
const open = (account: Partial<typeof nothing> & { advice?: Record<string, number> }) =>
  stepsOf({ ...nothing, ...account })
    .filter((step) => !step.done)
    .map((step) => step.name);

describe("the first steps", () => {
  it("follow from what the account holds", () => {
    expect(open({})).toEqual(["cards", "costs", "price"]);
    expect(open({ copies: 5, raw: 3, advice: { insufficient_data: 3 } })).toEqual([
      "costs",
      "price",
    ]);
    expect(open({ copies: 5, raw: 3, hasCosts: true, answered: 1 })).toEqual([]);
    expect(open({ copies: 5, raw: 3, hasCosts: true, advice: { inspect: 1 } })).toEqual([]);
  });

  it("end at the cards when there is nothing to grade", () => {
    expect(open({ copies: 5, raw: 0 })).toEqual([]);
  });
});
