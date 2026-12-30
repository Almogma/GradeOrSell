import type { GradePrice, Sales } from "@/lib/api/client";

export const DAYS = 90;

export type Liquidity = "high" | "medium" | "low" | "none";

/**
 * How often this printing is known to have sold in the last 90 days, in every grade. The
 * amount is of the currency that most of those sales have, because the others cannot be added.
 * Without single sales it is how many a source says that its medians rest on. `source` names it.
 */
export function liquidity(
  { summaries, items }: Sales,
  medians: Pick<GradePrice, "sales" | "days" | "source">[] = [],
  now = Date.now(),
) {
  const own = summaries.reduce((sum, summary) => sum + summary.last_quarter, 0);
  // Of one that goes back further, nobody knows how many sales are recent.
  const given = medians.filter(({ source, days }) => source && days !== null && days <= DAYS);
  const isGiven = own === 0 && given.length > 0;
  const count = isGiven ? given.reduce((sum, { sales }) => sum + sales, 0) : own;
  const source = isGiven ? given[0]?.source : undefined;
  const since = now - DAYS * 24 * 60 * 60 * 1000;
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
  return { level, count, source, volume, currency, newest };
}

function mostOf(names: string[]): string | undefined {
  const counts = new Map<string, number>();
  for (const name of names) counts.set(name, (counts.get(name) ?? 0) + 1);
  return [...counts].toSorted((one, other) => other[1] - one[1])[0]?.[0];
}
