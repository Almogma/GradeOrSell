import { AMOUNT, plainAmount } from "@/lib/amounts";
import type { Scenario, UsualCosts } from "@/lib/api/client";

/** What is in the fields: plain text, with rates in percent as people write them. */
export type ScenarioForm = {
  company: NonNullable<Scenario["company"]>;
  currency: Scenario["currency"];
  raw_value: string;
  /** Empty at a company with a price list: its price for the value of the card. */
  grading_fee: string;
  has_bulk: boolean;
  sending: string;
  shipping: string;
  other_costs: string;
  selling_rate: string;
  selling_fixed: string;
  outcomes: { grade: string | null; value: string; probability: string; upcharge: string }[];
};

/** The company whose prices the app knows. */
const LISTED = "PSA";
export const hasPriceList = (company: string) => company === LISTED;
/** An empty fee means the price list, where there is one. */
export const toFee = (company: string, fee: string): Pick<UsualCosts, "fees" | "grading_fee"> =>
  plainAmount(fee)
    ? { fees: "own", grading_fee: plainAmount(fee) }
    : { fees: hasPriceList(company) ? "price_list" : "own", grading_fee: null };

/** Zero stands for "nothing filled in" in most fields, so it is shown as an empty field. */
const orEmpty = (value: string | null | undefined) => (value === "0" ? "" : (value ?? ""));
/** A known value inside an empty field. A converted one has more decimals than money has. */
export const toPlaceholder = (amount: string | null | undefined) =>
  amount ? String(Number(Number(amount).toFixed(2))) : undefined;
export const toPercent = (fraction: string | undefined) =>
  orEmpty(String(Number((Number(fraction ?? 0) * 100).toFixed(4))));

/** Of a percentage, where a comma is always a decimal point. */
const number = (text: string) => text.trim().replace(",", ".");
// Six decimals are all that the API keeps, so nothing is lost on the way.
export const toFraction = (percent: string) =>
  number(percent) === "" ? "0" : String(Number((Number(number(percent)) / 100).toFixed(6)));

export function toForm(scenario: Scenario): ScenarioForm {
  return {
    company: scenario.company ?? "PSA",
    currency: scenario.currency,
    raw_value: scenario.raw_value ?? "",
    grading_fee: scenario.fees === "price_list" ? "" : (scenario.grading_fee ?? ""),
    has_bulk: scenario.has_bulk ?? false,
    sending: orEmpty(scenario.sending),
    shipping: orEmpty(scenario.shipping),
    other_costs: orEmpty(scenario.other_costs),
    selling_rate: toPercent(scenario.selling_rate),
    selling_fixed: orEmpty(scenario.selling_fixed),
    outcomes: scenario.outcomes.map(({ grade, value, probability, upcharge }) => ({
      grade,
      value: value ?? "",
      probability: toPercent(probability),
      upcharge: orEmpty(upcharge),
    })),
  };
}

export function toScenario(form: ScenarioForm): Scenario {
  return {
    company: form.company,
    currency: form.currency,
    raw_value: plainAmount(form.raw_value) || null,
    ...toFee(form.company, form.grading_fee),
    has_bulk: form.has_bulk,
    sending: plainAmount(form.sending) || "0",
    shipping: plainAmount(form.shipping) || "0",
    other_costs: plainAmount(form.other_costs) || "0",
    selling_rate: toFraction(form.selling_rate),
    selling_fixed: plainAmount(form.selling_fixed) || "0",
    outcomes: form.outcomes.map(({ grade, value, probability, upcharge }) => ({
      grade,
      value: plainAmount(value) || null,
      probability: toFraction(probability),
      upcharge: plainAmount(upcharge) || "0",
    })),
  };
}

const IS_AMOUNT = new RegExp(`^(?:${AMOUNT})$`);
const IS_RATE = /^\d{1,3}([.,]\d{1,4})?$/;

/** False while someone is still typing, so that half a number is not an error. */
export function isComplete(form: ScenarioForm): boolean {
  const { raw_value, grading_fee, sending, shipping, other_costs, selling_fixed, selling_rate } =
    form;
  const amounts = [raw_value, grading_fee, sending, shipping, other_costs, selling_fixed];
  const rates = [selling_rate];
  for (const { value, upcharge, probability } of form.outcomes) {
    amounts.push(value, upcharge);
    rates.push(probability);
  }
  const isEmptyOr = (rule: RegExp) => (text: string) =>
    text.trim() === "" || rule.test(text.trim());
  return (
    amounts.every(isEmptyOr(IS_AMOUNT)) &&
    rates.every(isEmptyOr(IS_RATE)) &&
    rates.every((text) => Number(number(text)) <= 100)
  );
}

/** Add the next whole grade below the lowest one, before "without a grade". */
export function withLowerGrade(form: ScenarioForm): ScenarioForm {
  const grades = form.outcomes.flatMap(({ grade }) => (grade === null ? [] : [Number(grade)]));
  const next = Math.ceil(Math.min(...grades)) - 1;
  if (next < 1) return form;
  const added = { grade: String(next), value: "", probability: "", upcharge: "" };
  const graded = form.outcomes.filter(({ grade }) => grade !== null);
  const ungraded = form.outcomes.filter(({ grade }) => grade === null);
  return { ...form, outcomes: [...graded, added, ...ungraded] };
}
