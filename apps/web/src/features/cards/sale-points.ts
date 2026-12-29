import type { PricePoint } from "@/components/chart/points";
import type { Sales, SaleSummary } from "@/lib/api/client";

type Compared = Pick<SaleSummary, "grading_company" | "grade" | "condition" | "currency">;

/** Fewer sales than this are easier to read in the list. */
export const ENOUGH_FOR_CHART = 3;

/** Equal for sales that can be compared with each other. */
export const bucketKey = (item: Compared): string =>
  [item.grading_company, item.grade, item.condition, item.currency].join();

export type SalePoint = PricePoint & { id: string };

/** The sales of each group that has enough of them, oldest first. The largest group leads. */
export function chartGroups({ items, summaries }: Sales) {
  return summaries
    .map((summary) => ({
      summary,
      points: items
        .filter((sale) => bucketKey(sale) === bucketKey(summary))
        .map((sale): SalePoint => ({
          id: sale.id,
          at: Date.parse(sale.sold_on),
          amount: Number(sale.amount),
          isUnusual: sale.is_unusual,
        }))
        .toSorted((one, other) => one.at - other.at),
    }))
    .filter(({ points }) => points.length >= ENOUGH_FOR_CHART)
    .toSorted((one, other) => other.points.length - one.points.length);
}
