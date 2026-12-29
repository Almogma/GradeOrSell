import type { CardPrice } from "@/lib/api/client";

export type PricePoint = { at: number; amount: number };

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
