import type { paths } from "@/lib/api/schema";

type Query = NonNullable<paths["/api/v1/market-intelligence"]["get"]["parameters"]["query"]>;

/** In the user's currency. */
export const budgets = [20, 50, 100, 250, 500, 1000, 2500, 5000, 10000] as const;
export const risks = ["conservative", "balanced", "aggressive"] as const satisfies Query["risk"][];
/** How long the cards are kept, in weeks. */
export const periods = ["13", "26", "52"] as const satisfies Query["weeks"][];
/** A game in one language. Others have no past prices to judge a ranking by. */
export const markets = ["pokemon-en", "one-piece-en", "pokemon-ja"] as const;
export const LEAST = 1;
export const MOST = 1_000_000;

/** Kept in the address, like the filters of a list. */
export type Choices = {
  budget: number;
  risk: (typeof risks)[number];
  weeks: (typeof periods)[number];
  market: (typeof markets)[number] | "";
};

export const usual: Choices = { budget: 500, risk: "balanced", weeks: "52", market: "" };

export function budgetOf(text: string | null): number | undefined {
  const amount = Math.round(Number(text) * 100) / 100;
  return text?.trim() && amount >= LEAST && amount <= MOST ? amount : undefined;
}

export function parseChoices(params: Pick<URLSearchParams, "get">): Choices {
  const one = <T extends string, D extends string>(name: string, all: readonly T[], other: D) =>
    all.find((item) => item === params.get(name)) ?? other;
  return {
    budget: budgetOf(params.get("budget")) ?? usual.budget,
    risk: one("risk", risks, usual.risk),
    weeks: one("weeks", periods, usual.weeks),
    market: one("market", markets, ""),
  };
}

export function toAddress(choices: Choices): string {
  const chosen = Object.entries(choices).filter(
    ([name, value]) => value !== usual[name as keyof Choices],
  );
  const query = new URLSearchParams(chosen.map(([name, value]) => [name, String(value)]));
  return chosen.length > 0 ? `/market-intelligence?${query}` : "/market-intelligence";
}

export function toQuery({ budget, risk, weeks, market }: Choices): Query {
  const cut = market.lastIndexOf("-");
  return {
    budget: String(budget),
    risk,
    weeks,
    ...(market && {
      game: market.slice(0, cut),
      language: market.slice(cut + 1) as NonNullable<Query["language"]>,
    }),
  };
}

const SLIDER = { least: 10, most: 10_000 };
export const STEPS = 100;

/** Each step of the slider is the same part more, so that small budgets get room too. */
export function amountAt(step: number): number {
  const exact = SLIDER.least * (SLIDER.most / SLIDER.least) ** (step / STEPS);
  const round = 10 ** Math.max(0, Math.floor(Math.log10(exact) - 0.7));
  return Math.round(exact / round) * round;
}

export function stepOf(amount: number): number {
  const share = Math.log(amount / SLIDER.least) / Math.log(SLIDER.most / SLIDER.least);
  return Math.round(Math.min(1, Math.max(0, share)) * STEPS);
}
