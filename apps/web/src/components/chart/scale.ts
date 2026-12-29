/** Round numbers for the lines of a chart, all of them inside the two ends. */
export function niceTicks(low: number, high: number, wanted = 4): number[] {
  const rough = (high - low) / wanted;
  if (!Number.isFinite(rough) || rough <= 0) return [low];
  const size = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 2.5, 5, 10].map((factor) => factor * size).find((one) => one >= rough);
  if (!step) return [low];
  const first = Math.ceil(low / step - 1e-9);
  const last = Math.floor(high / step + 1e-9);
  return Array.from({ length: Math.max(0, last - first + 1) }, (_, index) =>
    Number(((first + index) * step).toPrecision(12)),
  );
}

/**
 * The part of the axis that is shown: a little more than the values, so that no mark is cut.
 * It never goes below zero, because no price does.
 */
export function domainOf(amounts: readonly number[]): [number, number] {
  const [low, high] = [Math.min(...amounts), Math.max(...amounts)];
  const room = high === low ? Math.max(Math.abs(high) * 0.1, 1) : (high - low) * 0.1;
  return [low >= 0 ? Math.max(0, low - room) : low - room, high + room];
}

const DAY = 24 * 60 * 60 * 1000;

/** Moments at the same distance, each at the start of a day, as many as there is room for. */
export function dayTicks(start: number, end: number, most: number): number[] {
  const days = Math.floor((end - start) / DAY);
  const count = Math.min(most, days);
  if (count < 1) return [];
  const step = Math.ceil(days / count);
  const first = Math.ceil(start / DAY) * DAY;
  const ticks: number[] = [];
  for (let at = first + Math.floor(step / 2) * DAY; at <= end; at += step * DAY) ticks.push(at);
  return ticks;
}
