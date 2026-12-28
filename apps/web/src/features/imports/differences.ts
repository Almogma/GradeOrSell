import type { ImportReview } from "@/lib/api/client";

export type CopyValues = ImportReview["changes"][number]["before"];

const names = ["price", "expenses", "acquired_on", "source", "condition", "notes"] as const;

/** The values to show for a changed copy. An amount also changes with its currency. */
export function differences(before: CopyValues, after: CopyValues) {
  const isAmount = (name: string) => name === "price" || name === "expenses";
  return names
    .filter(
      (name) =>
        after[name] !== before[name] ||
        (isAmount(name) && after[name] && after.currency !== before.currency),
    )
    .map((name) => ({ name, isReplaced: Boolean(before[name]) }));
}
