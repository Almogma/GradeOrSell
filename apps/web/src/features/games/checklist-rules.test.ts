import { expect, it } from "vitest";
import type { Game } from "@/lib/api/client";
import {
  byRarity,
  choose,
  costToComplete,
  pictures,
  everything,
  rarityLabel,
  setCodeOf,
  type ListedCard,
} from "./checklist-rules";

const game = {
  rarities: [
    { code: "C", name: "Common" },
    { code: "SEC", name: "Secret Rare" },
    { code: "DON!!", name: "" },
  ],
  set_in_number: "((?:OP|EB)\\d{2})-\\d+",
} as unknown as Game;

const card = (number: string, copies: number, ...amounts: (string | null)[]): ListedCard => ({
  number,
  name: `Card ${number}`,
  rarity: "C",
  traits: { color: ["Red", "Blue"] },
  copies,
  card_id: null,
  printings: amounts.map((amount) => ({
    name: "",
    finish: "",
    amount,
    currency: amount && "USD",
    url: "",
    picture_url: "",
    copies: 0,
  })),
});
const cards = [card("1", 1, "9"), card("2", 0, "5", "2.5", null), card("3", 0, null)];

it("shows the ordinary printing first, and each picture once", () => {
  const { printings, ...rest } = card("1", 0, "1", "2", "3");
  const [first, second, third] = printings.map((printing) => ({ ...printing }));
  const shown = { ...rest, printings: [first!, { ...second!, picture_url: "a" }] };
  expect(
    pictures({ ...shown, printings: [...shown.printings, { ...third!, picture_url: "a" }] }),
  ).toEqual(["a"]);
});

it("adds up the cheapest printing of each missing card", () => {
  expect(costToComplete(cards)).toEqual({
    missing: 2,
    unpriced: 1,
    currency: "USD",
    amount: 2.5,
  });
});

it("shows what was asked for", () => {
  const numbers = (choice: Partial<typeof everything>) =>
    choose(cards, { ...everything, ...choice }).map(({ number }) => number);
  expect(numbers({ show: "missing" })).toEqual(["2", "3"]);
  expect(numbers({ show: "here" })).toEqual(["1"]);
  expect(numbers({ text: "card 3" })).toEqual(["3"]);
  expect(numbers({ traits: { color: "Blue", type: "" } })).toHaveLength(3);
  expect(numbers({ traits: { color: "Green" } })).toEqual([]);
});

it("orders rarities as the game does", () => {
  expect(byRarity(game, ["Zebra", "SEC", "", "C", "Alpha", "C"])).toEqual([
    "C",
    "SEC",
    "Alpha",
    "Zebra",
  ]);
  expect(rarityLabel(game, "SEC")).toBe("SEC (Secret Rare)");
  expect(rarityLabel(game, "DON!!")).toBe("DON!!");
});

it("reads the set from a number that holds it", () => {
  expect(setCodeOf(game, " op05-119 ")).toBe("OP05");
  expect(setCodeOf(game, "P-001")).toBe("");
  expect(setCodeOf(undefined, "OP05-119")).toBe("");
});
