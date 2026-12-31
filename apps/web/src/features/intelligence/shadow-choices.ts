import type { components, paths } from "@/lib/api/schema";

type Query = NonNullable<paths["/api/v1/market-intelligence/shadow"]["get"]["parameters"]["query"]>;
export type Strategy = NonNullable<Query["strategy"]>;
export type StrategyRecord = components["schemas"]["RecordOfStrategy"];
export type Performance = components["schemas"]["PerformanceRow"];

export const periods = [7, 30, 90, 180, 365] as const;
/** In the order in which they are shown. The last three are what the others have to beat. */
export const strategies = [
  "heat",
  "undervalued",
  "undervalued_open",
  "grading",
  "grading_open",
  "long_term",
  "diversified",
  "random",
  "benchmark",
  "cash",
] as const satisfies Strategy[];
export const isComparison = (strategy: Strategy) =>
  strategy === "random" || strategy === "benchmark" || strategy === "cash";

export type ShadowChoices = { budget: number; days: number; strategy: Strategy };
export const usualShadow: ShadowChoices = { budget: 500, days: 30, strategy: "long_term" };

/** The server says which budgets there are, and refuses another one. */
export function parseShadow(params: Pick<URLSearchParams, "get">): ShadowChoices {
  const budget = Number(params.get("budget"));
  return {
    budget: Number.isInteger(budget) && budget > 0 ? budget : usualShadow.budget,
    days: periods.find((days) => String(days) === params.get("days")) ?? usualShadow.days,
    strategy: strategies.find((one) => one === params.get("strategy")) ?? usualShadow.strategy,
  };
}

export function toShadowAddress(choices: ShadowChoices): string {
  const query = new URLSearchParams(
    Object.entries(choices)
      .filter(([name, value]) => value !== usualShadow[name as keyof ShadowChoices])
      .map(([name, value]) => [name, String(value)]),
  ).toString();
  return `/market-intelligence/shadow${query && `?${query}`}`;
}

/** Null: so many days have not passed since any of its rounds. */
export const after = (record: StrategyRecord, days: number): Performance | null =>
  record.performances.find((one) => one.days === days) ?? null;
