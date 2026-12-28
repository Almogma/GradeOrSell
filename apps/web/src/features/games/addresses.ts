import type { ImportedCard } from "./checklist-rules";

export const gameAddress = (slug: string) => `/games/${slug}`;

/** The checklist of a set. A set has no id of its own, so its name says which one it is. */
export function setAddress(game: string, language: string, name: string): string {
  return `${gameAddress(game)}/set?${new URLSearchParams({ language, name })}`;
}

/** The form for a new card, filled in with a card of a checklist. */
export function newCardAddress(card: ImportedCard): string {
  return `/cards/new?${new URLSearchParams(card)}`;
}
