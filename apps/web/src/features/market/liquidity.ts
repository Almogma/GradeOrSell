import type { Sales } from "@/lib/api/client";

export type Liquidity = "high" | "medium" | "low" | "none";

/**
 * How often this printing is known to have sold in the last 90 days, in every grade. The
 * amount is of the currency that most of those sales have, because the others cannot be added.
 */
export function liquidity({ summaries, items }: Sales, now = Date.now()) {
  const count = summaries.reduce((sum, summary) => sum + summary.last_quarter, 0);
  const since = now - 90 * 24 * 60 * 60 * 1000;
  const recent = items.filter(({ sold_on }) => Date.parse(sold_on) >= since);
  const currency = recent[0] && mostOf(recent.map((sale) => sale.currency));
  const volume = recent
    .filter((sale) => sale.currency === currency)
    .reduce((sum, { amount }) => sum + Number(amount), 0);
  const newest = items
    .map(({ sold_on }) => sold_on)
    .toSorted()
    .at(-1);
  const level: Liquidity =
    count >= 12 ? "high" : count >= 4 ? "medium" : count >= 1 ? "low" : "none";
  return { level, count, volume, currency, newest };
}

function mostOf(names: string[]): string | undefined {
  const counts = new Map<string, number>();
  for (const name of names) counts.set(name, (counts.get(name) ?? 0) + 1);
  return [...counts].toSorted((one, other) => other[1] - one[1])[0]?.[0];
}
