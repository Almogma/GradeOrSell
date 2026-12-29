import type { GradePrice } from "@/lib/api/client";

export type GainTone = "good" | "bad" | "unsure" | "none";

export function toneOf({ versus_raw, confidence }: GradePrice): GainTone {
  if (versus_raw === null) return "none";
  if (confidence?.doubts.length) return "unsure";
  return Number(versus_raw) > 0 ? "good" : "bad";
}

/** Whether to say what a grade leaves. A gain at a doubtful price would only raise hopes. */
export const isGainShown = (grade: GradePrice) =>
  grade.versus_raw !== null && !(toneOf(grade) === "unsure" && Number(grade.versus_raw) > 0);
