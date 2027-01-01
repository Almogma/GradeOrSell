import { isGainShown } from "@/features/graded-sales/gain";
import type { CopyInfo, GradePrice, GradedPriceRow } from "@/lib/api/client";

/** One way to sell a card: as it is, or with a grade. Amounts are for drawing and adding only. */
export type Option = {
  name: "RAW" | string;
  tone: "raw" | "nine" | "ten";
  /** What a buyer pays. */
  gross: number | null;
  /** What is left after the fees of the sale and, for a grade, after everything that it cost. */
  net: number | null;
  /** The net amount rests on a price that cannot be relied on. */
  isDoubtful: boolean;
  grade: GradePrice | null;
};

const number = (amount: string | null) => (amount === null ? null : Number(amount));

/** Selling raw, with a 9 and with a 10, in the order in which they are always shown. */
export function options(row: GradedPriceRow): Option[] {
  const rawNet = number(row.raw_net);
  const [ten, nine] = row.prices;
  const graded = (grade: GradePrice, tone: "nine" | "ten"): Option => {
    const versus = number(grade.versus_raw);
    return {
      name: `${row.company} ${grade.grade}`,
      tone,
      gross: number(grade.value),
      net: rawNet === null || versus === null || !isGainShown(grade) ? null : rawNet + versus,
      isDoubtful: versus !== null && !isGainShown(grade),
      grade,
    };
  };
  return [
    {
      name: "RAW",
      tone: "raw",
      gross: number(row.raw_value),
      net: rawNet,
      isDoubtful: false,
      grade: null,
    },
    ...(nine ? [graded(nine, "nine")] : []),
    ...(ten ? [graded(ten, "ten")] : []),
  ];
}

/** What a copy cost and what it gained. A price of zero is known: it was a gift. */
export function holding(
  { price, expenses, currency }: Pick<CopyInfo, "price" | "expenses" | "currency">,
  worth: { amount: string | null | undefined; currency: string | null | undefined },
): { paid?: number; change?: number; rate?: number | undefined } {
  if (price == null) return {};
  const paid = Number(price) + Number(expenses ?? 0);
  if (!worth.amount || worth.currency !== currency) return { paid };
  const change = Number(worth.amount) - paid;
  return { paid, change, rate: paid > 0 ? change / paid : undefined };
}
