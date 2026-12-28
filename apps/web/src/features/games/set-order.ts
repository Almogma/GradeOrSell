import type { OwnedSet } from "@/lib/api/client";

export const setOrders = ["newest", "closest", "copies"] as const;
export type SetOrder = (typeof setOrders)[number];

/** The API gives the newest first. "Closest" are those with the largest part already here. */
export function orderSets(sets: OwnedSet[], order: SetOrder): OwnedSet[] {
  const part = ({ have, cards }: OwnedSet) => (cards ? have / cards : -1);
  if (order === "closest") return sets.toSorted((a, b) => part(b) - part(a));
  if (order === "copies") return sets.toSorted((a, b) => b.copies - a.copies);
  return sets;
}
