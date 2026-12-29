import type { CardPrices, GradedPriceRow, GradePrice } from "@/lib/api/client";

export type GainTone = "good" | "bad" | "unsure" | "none";

export function toneOf({ versus_raw, confidence }: GradePrice): GainTone {
  if (versus_raw === null) return "none";
  if (confidence?.doubts.length) return "unsure";
  return Number(versus_raw) > 0 ? "good" : "bad";
}

/** Whether to say what a grade leaves. A gain at a doubtful price would only raise hopes. */
export const isGainShown = (grade: GradePrice) =>
  grade.versus_raw !== null && !(toneOf(grade) === "unsure" && Number(grade.versus_raw) > 0);

/** Whether grading pays, by the same rules as the list of graded prices. */
export function stateOf({
  prices: [ten, nine],
}: Pick<CardPrices, "prices">): GradedPriceRow["state"] {
  if (nine && toneOf(nine) === "good") return "pays_at_9";
  if (ten && toneOf(ten) === "good") return "pays_at_10";
  if ([nine, ten].some((grade) => grade && Number(grade.versus_raw) > 0)) return "may_pay";
  return ten && ten.versus_raw !== null ? "does_not_pay" : "unknown";
}
