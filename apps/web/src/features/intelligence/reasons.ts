import type { Opportunity } from "./queries";

export const parts = ["offers", "breadth", "character", "comparables"] as const;
type Part = (typeof parts)[number];

/** A part of the score above it speaks for a card, and one below the other speaks against it. */
const HIGH = 60;
const LOW = 40;
const TAXED = 1.12;

export type Against =
  | "falling"
  | "narrow"
  | "crowded"
  | "character"
  | "dear"
  | "unknown"
  | "taxed"
  | "grading_loses"
  | "unsold";

export function reasonsFor({ parts: scores, unknown }: Opportunity): Part[] {
  return parts
    .filter((part) => !unknown.includes(part) && (scores[part] ?? 0) >= HIGH)
    .toSorted((one, other) => (scores[other] ?? 0) - (scores[one] ?? 0));
}

/** What speaks against a card, from its own numbers. The risks of all cards are said once. */
export function reasonsAgainst(card: Opportunity): Against[] {
  const { parts: scores, unknown, month_change, cost, pay, graded, sales } = card;
  const isLow = (part: Part) => !unknown.includes(part) && (scores[part] ?? 100) < LOW;
  const found: [Against, boolean][] = [
    ["falling", Number(month_change ?? 0) <= -0.05],
    ["crowded", isLow("offers")],
    ["narrow", isLow("breadth")],
    ["character", isLow("character")],
    ["dear", isLow("comparables")],
    ["unknown", unknown.length > 0],
    ["taxed", Number(cost) / Number(pay) > TAXED && Number(cost) > 75],
    ["grading_loses", graded?.average != null && Number(graded.average) < 0],
    ["unsold", sales?.pace === "hardly"],
  ];
  return found.filter(([, holds]) => holds).map(([reason]) => reason);
}

/** What to do with a copy that is bought, as far as the graded prices say it. */
export function rawOrGraded({ graded }: Opportunity): "unknown" | "unsure" | "grade" | "raw" {
  if (!graded || graded.average == null) return "unknown";
  if (graded.caution) return "unsure";
  return Number(graded.average) > 0 ? "grade" : "raw";
}
