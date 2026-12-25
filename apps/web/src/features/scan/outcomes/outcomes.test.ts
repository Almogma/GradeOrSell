import { describe, expect, it } from "vitest";
import type { AssessmentOutcome } from "@/lib/api/client";
import { checkCentering, summarize } from "./outcomes";

type Grade = { company?: string; grade: string | null };
/** Left border in millimetres, where the right one is 3: 3 is 50/50 and 4.5 is 60/40. */
type Left = number | null | undefined;

function outcome({ company = "PSA", grade }: Grade, front: Left, back: Left): AssessmentOutcome {
  const sides = Object.entries({ front, back }).flatMap(([side, left]) =>
    left === undefined
      ? []
      : [
          {
            side,
            borders: left === null ? null : { top: 3, bottom: 3, right: 3, left },
            evidence: {
              border_errors:
                left === null ? null : { top: 0.1, bottom: 0.1, right: 0.1, left: 0.1 },
            },
          },
        ],
  );
  return {
    card: { copy_info: { grading_company: company, grade } },
    assessment: { sides },
  } as unknown as AssessmentOutcome;
}

describe("checkCentering", () => {
  it.each([
    ["a 10 within the limits", outcome({ grade: "10" }, 3, 3), "agrees"],
    ["a 10 outside the front limit", outcome({ grade: "10.0" }, 4.5, 3), "contradicts"],
    ["a 10 outside, other side missing", outcome({ grade: "10" }, 4.5, undefined), "contradicts"],
    ["the wider limit of the back", outcome({ grade: "10" }, 3, 4.5), "agrees"],
    ["a 9 outside the limit", outcome({ grade: "9" }, 4.5, 3), "agrees"],
    ["a 9 within the limits", outcome({ grade: "9" }, 3, 3), "otherReason"],
    ["a result near the limit", outcome({ grade: "10" }, 3.66, 3), "borderline"],
    ["a side that was not scanned", outcome({ grade: "10" }, 3, undefined), "unmeasured"],
    ["a side without a border", outcome({ grade: "10" }, null, 3), "unmeasured"],
    ["a company without a known limit", outcome({ company: "BGS", grade: "10" }, 3, 3), "noLimit"],
    ["a holder without a number", outcome({ grade: null }, 3, 3), "noLimit"],
  ])("%s", (_, found, expected) => {
    expect(checkCentering(found)).toBe(expected);
  });
});

it("counts only what a grade can confirm or contradict", () => {
  expect(summarize(["agrees", "contradicts", "agrees", "otherReason", "noLimit"])).toEqual({
    agrees: 2,
    contradicts: 1,
    undecided: 2,
  });
});
