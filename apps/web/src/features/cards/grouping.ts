import type { Card } from "@/lib/api/client";

/** Copies that differ in nothing the list shows. There is always at least one. */
export type CopyGroup = readonly [Card, ...Card[]];

const looks = ({ card, copy_info, estimate, collection_name }: Card) =>
  JSON.stringify([
    card,
    collection_name,
    copy_info.condition,
    copy_info.grading_company,
    copy_info.grade,
    copy_info.grade_label,
    copy_info.price,
    copy_info.currency,
    estimate,
  ]);

/** Neighbours that look the same become one entry. The order stays as the API gave it. */
export function groupCopies(cards: readonly Card[]): CopyGroup[] {
  const groups: [Card, ...Card[]][] = [];
  for (const card of cards) {
    const last = groups.at(-1);
    if (last && looks(last[0]) === looks(card)) last.push(card);
    else groups.push([card]);
  }
  return groups;
}
