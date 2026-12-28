import { describe, expect, it } from "vitest";
import type { Card } from "@/lib/api/client";
import { groupCopies } from "./grouping";

const card = (id: string, name: string, price: string | null = null) =>
  ({
    id,
    card: { name },
    copy_info: { condition: "near_mint", price, notes: id },
    collection_name: "Binder",
    estimate: null,
  }) as unknown as Card;
const ids = (cards: Card[]) => groupCopies(cards).map((group) => group.map(({ id }) => id));

describe("copies in a list", () => {
  it("are one entry when they look the same, whatever their notes say", () => {
    expect(ids([card("1", "Nami"), card("2", "Nami"), card("3", "Zoro")])).toEqual([
      ["1", "2"],
      ["3"],
    ]);
  });

  it("stay apart when something shown differs or another card is between them", () => {
    expect(ids([card("1", "Nami"), card("2", "Nami", "5")])).toEqual([["1"], ["2"]]);
    expect(ids([card("1", "Nami"), card("2", "Zoro"), card("3", "Nami")])).toHaveLength(3);
    expect(ids([])).toEqual([]);
  });
});
