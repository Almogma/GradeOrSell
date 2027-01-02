import { plainAmount } from "@/lib/amounts";
import type { paths } from "@/lib/api/schema";

type Query = NonNullable<paths["/api/v1/market-intelligence"]["get"]["parameters"]["query"]>;

/** In the user's currency. */
export const budgets = [20, 50, 100, 250, 500, 1000, 2500, 5000, 10000] as const;
/** Everything with its state, or only what the independent reviewer let through. */
export const modes = ["research", "validated"] as const satisfies Query["mode"][];
/** A game in one language. Others have no past prices to judge a ranking by. */
export const markets = ["pokemon-en", "one-piece-en", "pokemon-ja"] as const;
export const LEAST = 1;
/** Above a million dollars in every currency. */
export const MOST = 1_000_000_000;

/** Kept in the address, like the filters of a list. */
export type Choices = {
  budget: number;
  mode: (typeof modes)[number];
  market: (typeof markets)[number] | "";
};

export const usual: Choices = { budget: 500, mode: "research", market: "" };

/** What was typed or stands in the address: "1,200" is a thousand and two hundred. */
export function budgetOf(text: string | null): number | undefined {
  const amount = Math.round(Number(plainAmount(text ?? "")) * 100) / 100;
  return text?.trim() && amount >= LEAST && amount <= MOST ? amount : undefined;
}

export function parseChoices(params: Pick<URLSearchParams, "get">): Choices {
  const one = <T extends string, D extends string>(name: string, all: readonly T[], other: D) =>
    all.find((item) => item === params.get(name)) ?? other;
  return {
    budget: budgetOf(params.get("budget")) ?? usual.budget,
    mode: one("mode", modes, usual.mode),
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

export function toQuery({ budget, mode, market }: Choices): Query {
  const cut = market.lastIndexOf("-");
  return {
    budget: String(budget),
    mode,
    ...(market && {
      game: market.slice(0, cut),
      language: market.slice(cut + 1) as NonNullable<Query["language"]>,
    }),
  };
}

const SLIDER = { least: 10, most: 10_000 };
export const STEPS = 60;

/** Each step of the slider is the same part more, so that small budgets get room too.
 * No two steps are the same amount, or an arrow key would stay where it is. */
export function amountAt(step: number): number {
  const exact = SLIDER.least * (SLIDER.most / SLIDER.least) ** (step / STEPS);
  const round = 10 ** Math.max(0, Math.floor(Math.log10(exact) - 1));
  return Math.round(exact / round) * round;
}

export function stepOf(amount: number): number {
  const share = Math.log(amount / SLIDER.least) / Math.log(SLIDER.most / SLIDER.least);
  return Math.round(Math.min(1, Math.max(0, share)) * STEPS);
}
