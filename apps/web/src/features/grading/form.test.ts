import { describe, expect, it } from "vitest";
import { isComplete, toForm, toPlaceholder, toScenario, withLowerGrade } from "./form";
import type { Scenario } from "@/lib/api/client";

const scenario: Scenario = {
  company: "PSA",
  currency: "USD",
  raw_value: null,
  grading_fee: "24.99",
  shipping: "0",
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

  it("reads a comma as a decimal point", () => {
    expect(toScenario({ ...toForm(scenario), grading_fee: " 12,5 " }).grading_fee).toBe("12.5");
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
