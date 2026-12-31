import type { Tone } from "@/components/ui/badge";
import type { Assessed, Closed } from "./queries";

export type Status = Assessed["status"];

/** Each word has one meaning on every list. The gates that it comes from are beside it. */
export const toneOf: Record<Status, Tone> = {
  verified: "good",
  experimental: "accent",
  insufficient: "neutral",
  stale: "warn",
  suspicious: "danger",
  rejected: "danger",
};

const scores = [
  "market_heat",
  "valuation_quality",
  "liquidity",
  "grading_economics",
  "data_confidence",
  "manipulation_risk",
  "historical_evidence",
] as const;

/** The marks that the server sent. While the advice is paused, the one on grading is not among them. */
export function scoresOf({ scores: sent }: Pick<Assessed, "scores">) {
  return scores.filter((score) => sent[score] !== undefined);
}

/** Of all the reasons each one once, because one fact can close several gates. */
export function reasonsOf(closed: Closed[]): Closed["reason"][] {
  return [...new Set(closed.map(({ reason }) => reason))];
}

/** Counts by name, the largest first. */
export function largest<Name extends string>(counts: Record<Name, number>): [Name, number][] {
  return (Object.entries(counts) as [Name, number][]).toSorted(
    ([one, count], [other, more]) => more - count || one.localeCompare(other),
  );
}

const DAY = 24 * 60 * 60 * 1000;
/** The price source writes new prices every day. */
const LATE = 3;

/** Whole days between a day such as 2026-12-31 and now, or null when it is not late. */
export function daysLate(day: string | null, now: number): number | null {
  if (!day) return null;
  const days = Math.floor((now - Date.parse(day)) / DAY);
  return days >= LATE ? days : null;
}
