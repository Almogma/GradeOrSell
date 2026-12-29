import { after, valueAt, type PricePoint } from "@/features/cards/price-history";
import { nearest } from "@/features/cards/sale-points";
import type { CardPopulation, Sales, SaleSummary } from "@/lib/api/client";

const DAY = 24 * 60 * 60 * 1000;

/** How far back a chart looks, in days. */
export const periods = { "1M": 30, "3M": 91, "6M": 182, "12M": 365, MAX: undefined } as const;
export type Period = keyof typeof periods;
export const periodNames = Object.keys(periods) as Period[];

export type Series = {
  name: string;
  /** The leading series is gold. */
  tone: "gold" | "blue";
  /** A price or a count is valid until the next one. A sale stands alone. */
  look: "steps" | "dots";
  /** A step line is interrupted where nothing was known. */
  parts: PricePoint[][];
};

/** What happened since the start of a period, and that start. */
export function inPeriod(series: Series[], period: Period, now: number) {
  const days = periods[period];
  if (days === undefined) {
    const first = Math.min(...series.flatMap(({ parts }) => parts.flat().map(({ at }) => at)));
    return { series, start: Number.isFinite(first) ? first : now };
  }
  const start = now - days * DAY;
  return {
    start,
    series: series.map((one) => ({
      ...one,
      parts:
        one.look === "steps"
          ? after(one.parts, start)
          : one.parts.map((part) => part.filter(({ at }) => at >= start)),
    })),
  };
}

/** From the first value to the last one. Nothing for a single value. */
export function changeOf({ parts }: Series): { amount: number; rate: number } | undefined {
  const points = parts.flat();
  const [first, last] = [points[0], points.at(-1)];
  if (!first || !last || first.at === last.at || first.amount === 0) return undefined;
  const amount = last.amount - first.amount;
  return { amount, rate: amount / first.amount };
}

/** What each series says at a moment: the value that was valid, or the sale next to it. */
export function readings(series: Series[], moment: number) {
  const dots = series.flatMap((one) =>
    one.look === "dots" ? one.parts.flat().map((point) => ({ series: one, point })) : [],
  );
  const sale = nearest(dots, ({ point }) => Math.abs(point.at - moment));
  if (sale) return [sale];
  return series.flatMap((one) => {
    const amount = valueAt(one.parts, moment);
    return amount === undefined ? [] : [{ series: one, point: { at: moment, amount } }];
  });
}

const TOP = [
  { grade: "10", tone: "gold" },
  { grade: "9", tone: "blue" },
] as const;

const COMPANY = "PSA";

/** The sales of a 10 and of a 9, in the currency that most of them have. */
export function gradedSeries({ items }: Pick<Sales, "items">) {
  const graded = items.filter(
    ({ grading_company, grade }) =>
      grading_company === COMPANY && TOP.some((top) => top.grade === grade),
  );
  const counts = new Map<string, number>();
  for (const { currency } of graded) counts.set(currency, (counts.get(currency) ?? 0) + 1);
  const currency = [...counts].toSorted((one, other) => other[1] - one[1])[0]?.[0];
  const series = TOP.map(({ grade, tone }): Series => ({
    name: `${COMPANY} ${grade}`,
    tone,
    look: "dots",
    parts: [
      graded
        .filter((sale) => sale.grade === grade && sale.currency === currency)
        .map(({ sold_on, amount }) => ({ at: Date.parse(sold_on), amount: Number(amount) }))
        .toSorted((one, other) => one.at - other.at),
    ],
  })).filter(({ parts }) => parts.flat().length > 0);
  return { series, currency };
}

/** How many copies had each top grade, on the days on which that was read. */
export function populationSeries({ days }: Pick<CardPopulation, "days">): Series[] {
  if (days.length === 0) return [];
  return TOP.map(({ grade, tone }) => ({
    name: `${COMPANY} ${grade}`,
    tone,
    look: "steps" as const,
    parts: [
      days.map(({ day, ten, nine }) => ({
        at: Date.parse(day),
        amount: grade === "10" ? ten : nine,
      })),
    ],
  }));
}

export type GradePlate = {
  grade: string;
  price: { amount: string; currency: string } | undefined;
  /** Undefined: not known, which is not zero. */
  count: number | undefined;
};

/** Every grade that was given or has a price, the best first. */
export function gradePlates(
  counts: CardPopulation["grades"],
  prices: ReadonlyMap<string, GradePlate["price"]>,
): GradePlate[] {
  const known = new Map(counts.map(({ grade, count }) => [grade, count]));
  const others = counts.map(({ grade }) => grade).filter((grade) => !["10", "9"].includes(grade));
  return ["10", "9", ...others].map((grade) => ({
    grade,
    price: prices.get(grade),
    // Once the counts were read, a top grade that is missing there was never given.
    count: known.get(grade) ?? (counts.length > 0 ? 0 : undefined),
  }));
}

/** What the recorded sales say a grade is worth, for a copy that has no grading comparison. */
export function pricesFromSales(
  summaries: SaleSummary[],
  currency: string | undefined,
): Map<string, GradePlate["price"]> {
  return new Map(
    summaries.flatMap((one) =>
      one.grading_company === COMPANY && one.grade && one.value && one.currency === currency
        ? [[one.grade, { amount: one.value, currency: one.currency }] as const]
        : [],
    ),
  );
}

/** The part of all graded copies that got a 10. */
export function gemRate({ days }: Pick<CardPopulation, "days">) {
  const last = days.at(-1);
  if (!last || last.total === 0) return undefined;
  return { rate: last.ten / last.total, total: last.total, day: last.day };
}
