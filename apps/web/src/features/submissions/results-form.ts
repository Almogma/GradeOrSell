import type { ResultInput, SubmissionItem } from "@/lib/api/client";

/** What is chosen for one card: nothing yet, sent back without a grade, or a grade. */
export type ResultRow = { choice: string; certification: string };

export const WAITING = "";
export const NOT_GRADED = "none";

export function toRow(item: SubmissionItem): ResultRow {
  return {
    choice:
      item.outcome === "graded"
        ? (item.grade ?? item.grade_label)
        : item.outcome === "not_graded"
          ? NOT_GRADED
          : WAITING,
    certification: item.certification_number,
  };
}

export function toResult(item: SubmissionItem, { choice, certification }: ResultRow): ResultInput {
  const nothing = { item_id: item.id, grade: null, grade_label: "", certification_number: "" };
  if (choice === WAITING) return { ...nothing, outcome: "pending" };
  if (choice === NOT_GRADED) return { ...nothing, outcome: "not_graded" };
  const isNumber = /^\d+(\.5)?$/.test(choice);
  return {
    item_id: item.id,
    outcome: "graded",
    grade: isNumber ? choice : null,
    grade_label: isNumber ? item.grade_label : choice,
    certification_number: certification.trim(),
  };
}

/** Only the cards whose result differs from what is saved. */
export function changedResults(
  items: readonly SubmissionItem[],
  rows: Readonly<Record<string, ResultRow>>,
): ResultInput[] {
  return items.flatMap((item) => {
    const row = rows[item.id];
    if (!row) return [];
    const before = toRow(item);
    const isSame =
      row.choice === before.choice && row.certification.trim() === before.certification;
    return isSame ? [] : [toResult(item, row)];
  });
}
