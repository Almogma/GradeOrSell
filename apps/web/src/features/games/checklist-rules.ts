import type { Checklist, Game } from "@/lib/api/client";

export type ListedCard = Checklist["cards"][number];
export type ImportedCard = Record<
  "game" | "set_name" | "language" | "number" | "name" | "rarity",
  string
>;

export const shows = ["all", "missing", "here"] as const;
export type Show = (typeof shows)[number];

export type Choice = { show: Show; text: string; rarity: string; traits: Record<string, string> };
export const everything: Choice = { show: "all", text: "", rarity: "", traits: {} };

export function choose(cards: ListedCard[], choice: Choice): ListedCard[] {
  const words = choice.text.toLowerCase().split(/\s+/).filter(Boolean);
  const traits = Object.entries(choice.traits).filter(([, value]) => value);
  return cards.filter(
    (card) =>
      (choice.show === "all" || (choice.show === "here") === card.copies > 0) &&
      (!choice.rarity || card.rarity === choice.rarity) &&
      traits.every(([name, value]) => card.traits[name]?.includes(value)) &&
      words.every((word) => `${card.number} ${card.name}`.toLowerCase().includes(word)),
  );
}

export type Price = { amount: number; currency: string };

/** The cheapest printing that has an estimate. */
export function cheapest({ printings }: ListedCard): Price | undefined {
  return printings
    .flatMap(({ amount, currency }) =>
      amount && currency ? [{ amount: Number(amount), currency }] : [],
    )
    .sort((a, b) => a.amount - b.amount)[0];
}

/** Of the ordinary printing, or of the first one that has a picture. */
export function pictures({ printings }: ListedCard): string[] {
  return [...new Set(printings.map((printing) => printing.picture_url).filter(Boolean))];
}

/** What the missing cards cost together. A card without an estimate is counted, not guessed. */
export function costToComplete(cards: ListedCard[]) {
  const missing = cards.filter(({ copies }) => copies === 0);
  const prices = missing.flatMap((card) => cheapest(card) ?? []);
  return {
    missing: missing.length,
    unpriced: missing.length - prices.length,
    // One set comes from one source, which has one currency.
    currency: prices[0]?.currency,
    amount: prices.reduce((sum, { amount }) => sum + amount, 0),
  };
}

/** The game's own order from common to rare, and then what it does not know. */
export function byRarity(game: Game | undefined, rarities: Iterable<string>): string[] {
  const order = game?.rarities.map(({ code }) => code) ?? [];
  const place = (rarity: string) => {
    const index = order.indexOf(rarity);
    return index < 0 ? order.length : index;
  };
  return [...new Set(rarities)]
    .filter(Boolean)
    .sort((a, b) => place(a) - place(b) || a.localeCompare(b));
}

/** "SEC (Secret Rare)", or only the code where it is a word by itself. */
export function rarityLabel(game: Game | undefined, code: string): string {
  const name = game?.rarities.find((rarity) => rarity.code === code)?.name;
  return name ? `${code} (${name})` : code;
}

/** The set's code that a card number holds, such as OP05 in OP05-119. */
export function setCodeOf(game: Game | undefined, number: string): string {
  if (!game?.set_in_number) return "";
  return new RegExp(`^${game.set_in_number}`).exec(number.trim().toUpperCase())?.[1] ?? "";
}
