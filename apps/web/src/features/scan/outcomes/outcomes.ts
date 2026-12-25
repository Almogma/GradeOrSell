import type { AssessmentOutcome } from "@/lib/api/client";
import { centeringFrom } from "../vision/centering";
import { centeringStandards, compareWithLimit } from "../vision/standards";

/**
 * What an official grade says about our centering measurement.
 *
 * Companies publish limits for a 10 only as a requirement, so a 10 must be within them.
 * A lower grade can have any cause, so on its own it neither confirms nor contradicts.
 */
export type CenteringCheck =
  /** A 10 that was measured within the limit, or a lower grade measured outside it. */
  | "agrees"
  /** A 10 that was measured outside the limit. */
  | "contradicts"
  /** Within the measurement error of the limit. */
  | "borderline"
  /** A lower grade that was measured within the limit. */
  | "otherReason"
  /** A side was not scanned, or has no border to measure. */
  | "unmeasured"
  /** The company's limits were not read from its own page, or the holder has no number. */
  | "noLimit";

export function checkCentering({ card, assessment }: AssessmentOutcome): CenteringCheck {
  const { grading_company: company, grade } = card.copy_info;
  const standard = centeringStandards.find((item) => item.company === company);
  if (!standard || !grade) return "noLimit";

  const verdicts = (["front", "back"] as const).map((name) => {
    const side = assessment.sides.find((item) => item.side === name);
    const errors = side?.evidence.border_errors;
    if (!side?.borders || !errors) return "unmeasured" as const;
    return compareWithLimit(centeringFrom(side.borders, errors), standard[name]);
  });
  const isTen = Number(grade) === 10;
  // One side outside is enough, whatever is known about the other.
  if (verdicts.includes("outside")) return isTen ? "contradicts" : "agrees";
  if (verdicts.includes("unmeasured")) return "unmeasured";
  if (verdicts.includes("borderline")) return "borderline";
  return isTen ? "agrees" : "otherReason";
}

export type OutcomeSummary = { agrees: number; contradicts: number; undecided: number };

export function summarize(checks: CenteringCheck[]): OutcomeSummary {
  const count = (wanted: CenteringCheck) => checks.filter((check) => check === wanted).length;
  const agrees = count("agrees");
  const contradicts = count("contradicts");
  return { agrees, contradicts, undecided: checks.length - agrees - contradicts };
}

/** Below this many cards that could be checked, the counts are an anecdote. */
export const ENOUGH_CHECKED = 30;
