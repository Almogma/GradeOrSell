import type { Advice, WorthRow } from "@/lib/api/client";

/** What to do with a raw card, in the five answers that a collector needs. */
export type Decision = "strong" | "consider" | "sell" | "hold" | "insufficient";

const byRules: Record<Advice["category"], Decision> = {
  strong_grade: "strong",
  grade: "consider",
  conditional_grade: "consider",
  // The numbers are good, and the card itself still has to be looked at.
  inspect: "consider",
  sell_raw: "sell",
  hold: "hold",
  monitor: "hold",
  insufficient_data: "insufficient",
};

/**
 * The rules lead, because they know the owner's own costs and odds. Where they have too little
 * to go on, the comparison with PSA's counts answers. It is never called strong without odds
 * of the owner, since people send their best copies.
 */
const byMarket: Record<WorthRow["verdict"], Decision> = {
  safe: "consider",
  likely: "consider",
  promising: "consider",
  no_shares: "consider",
  unlikely: "sell",
  does_not_pay: "sell",
  unsure: "insufficient",
  unknown: "insufficient",
};

export function decide(category: Advice["category"], verdict: WorthRow["verdict"]): Decision {
  const decision = byRules[category];
  return decision === "insufficient" ? byMarket[verdict] : decision;
}
