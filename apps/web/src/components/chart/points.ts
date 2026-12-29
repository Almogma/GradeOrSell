import type { CardPrice } from "@/lib/api/client";

export type PricePoint = {
  at: number;
  amount: number;
  /** A sale far from the others. */
  isUnusual?: boolean;
};

export type SeriesTone = "raw" | "nine" | "ten" | "value";

export type Series = {
  name: string;
  /** A grade has the same colour in every chart. `value` is for anything else. */
  tone: SeriesTone;
  /** A price or a count is valid until the next one. A sale stands alone. */
  look: "steps" | "dots";
  /** A step line is interrupted where nothing was known. */
  parts: PricePoint[][];
};

/**
 * The points of the line, with the current price as its end. A day without a price breaks
 * the line, so each part is a list of its own.
 */
export function lines(history: CardPrice["history"], now: number): PricePoint[][] {
  const parts: PricePoint[][] = [];
  let current: PricePoint[] = [];
  for (const { observed_at, amount } of history) {
    const at = Date.parse(observed_at);
    if (amount === null) {
      // The last price was valid until the source stopped giving one.
      const last = current.at(-1);
      if (last) parts.push([...current, { at, amount: last.amount }]);
      current = [];
    } else {
      current.push({ at, amount: Number(amount) });
    }
  }
  const last = current.at(-1);
  if (last) parts.push([...current, { at: Math.max(now, last.at), amount: last.amount }]);
  return parts;
}

/** Only what happened after a moment, starting with the price that was valid then. */
export function after(parts: PricePoint[][], start: number): PricePoint[][] {
  return parts.flatMap((points) => {
    const later = points.filter(({ at }) => at > start);
    if (later.length === 0) return [];
    const before = points.findLast(({ at }) => at <= start);
    return [before ? [{ at: start, amount: before.amount }, ...later] : later];
  });
}

/** The price that was valid at a moment, or nothing when there was none. */
export function valueAt(parts: PricePoint[][], moment: number): number | undefined {
  const part = parts.find((points) => {
    const [first, last] = [points[0], points.at(-1)];
    return first && last && first.at <= moment && moment <= last.at;
  });
  return part?.findLast(({ at }) => at <= moment)?.amount;
}

/** The point next to a place on the chart. */
export function nearest<Point>(
  points: Point[],
  distance: (point: Point) => number,
): Point | undefined {
  return points.reduce<Point | undefined>(
    (best, point) => (best === undefined || distance(point) < distance(best) ? point : best),
    undefined,
  );
}

type Reading = { series: Series; point: PricePoint };

/** What each series says at a moment: the value that was valid, or the sale next to it. */
export function readings(series: readonly Series[], moment: number): Reading[] {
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
