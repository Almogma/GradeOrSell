import { describe, expect, it } from "vitest";
import { isComplete, toForm, toPlaceholder, toScenario, withLowerGrade } from "./form";
import type { Scenario } from "@/lib/api/client";

const scenario: Scenario = {
  company: "PSA",
  currency: "USD",
  raw_value: null,
  grading_fee: "24.99",
  fees: "own",
  has_bulk: false,
  shipping: "0",
  sending: "0",
  other_costs: "0",
  selling_rate: "0.1325",
  selling_fixed: "5",
  outcomes: [
    { grade: "10", value: "300", probability: "0.4", upcharge: "0" },
    { grade: null, value: null, probability: "0.07", upcharge: "0" },
  ],
};

describe("grading form", () => {
  it("rounds a stand-in value like money", () => {
    expect(toPlaceholder("330.2758")).toBe("330.28");
    expect(toPlaceholder("120")).toBe("120");
    expect(toPlaceholder(null)).toBeUndefined();
  });

  it("shows rates in percent and gives back what it got", () => {
    const form = toForm(scenario);
    expect(form.selling_rate).toBe("13.25");
    expect(form.outcomes.map(({ probability }) => probability)).toEqual(["40", "7"]);
    expect(form.shipping).toBe("");
    expect(toScenario(form)).toEqual(scenario);
  });

  it("reads a comma before three digits as thousands, but not in a percentage", () => {
    const typed = { ...toForm(scenario), raw_value: "1,200", selling_rate: "13,125" };
    expect(isComplete(typed)).toBe(true);
    expect(toScenario(typed)).toMatchObject({ raw_value: "1200", selling_rate: "0.13125" });
  });

  it("reads a comma as a decimal point", () => {
    expect(toScenario({ ...toForm(scenario), grading_fee: " 12,5 " }).grading_fee).toBe("12.5");
  });

  it("takes an empty fee for the price list, where there is one", () => {
    const empty = { ...toForm(scenario), grading_fee: " " };
    expect(toScenario(empty)).toMatchObject({ fees: "price_list", grading_fee: null });
    expect(toScenario({ ...empty, company: "BGS" })).toMatchObject({
      fees: "own",
      grading_fee: null,
    });
    const listed = { ...scenario, fees: "price_list", grading_fee: "24.99" } as const;
    expect(toForm(listed).grading_fee).toBe("");
  });

  it("waits while a number is half typed", () => {
    const form = toForm(scenario);
    expect(isComplete(form)).toBe(true);
    expect(isComplete({ ...form, grading_fee: "12." })).toBe(false);
    expect(isComplete({ ...form, selling_rate: "101" })).toBe(false);
  });

  it("adds the next lower grade above the ungraded outcome", () => {
    const grades = withLowerGrade(toForm(scenario)).outcomes.map(({ grade }) => grade);
    expect(grades).toEqual(["10", "9", null]);
  });
});
