import type { ValueOverTime } from "@/lib/api/client";

/** How much the value moved from the first point to the last. */
export function changeOf(points: ValueOverTime["points"]) {
  const [first, last] = [points[0], points.at(-1)];
  if (!first || !last || Number(first.amount) === 0) return undefined;
  const amount = Number(last.amount) - Number(first.amount);
  return { amount, fraction: amount / Number(first.amount) };
}
