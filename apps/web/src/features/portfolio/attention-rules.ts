import type { Opportunity, Submission } from "@/lib/api/client";

const gone: ReadonlySet<Submission["status"]> = new Set(["shipped", "received", "grading"]);
const worthwhile: ReadonlySet<string> = new Set(["strong_grade", "grade", "conditional_grade"]);

/** Submissions whose cards are not at home. */
export const away = (submissions: readonly Submission[]) =>
  submissions.filter(({ status }) => gone.has(status));

/** Past the day it was expected, in the time zone of the user. */
export function isLate({ expected_on }: Pick<Submission, "expected_on">, now: Date): boolean {
  if (!expected_on) return false;
  const [year = 0, month = 1, day = 1] = expected_on.split("-").map(Number);
  return now >= new Date(year, month - 1, day + 1);
}

/** Cards that could be graded, in the order they came in. */
export const promising = (items: readonly Opportunity[]) =>
  items.filter(({ result }) => worthwhile.has(result.advice.category));
