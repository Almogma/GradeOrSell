import type { paths } from "@/lib/api/schema";
import { languages } from "./options";

type Query = NonNullable<paths["/api/v1/cards"]["get"]["parameters"]["query"]>;

export const PAGE_SIZE = 50;
export const states = ["raw", "graded", "sealed"] as const;
export const priceStates = ["priced", "stale", "review", "missing"] as const;
export const costStates = ["known", "missing"] as const;

/** Each order has one useful direction, so the user picks a meaning and not a direction. */
const orders = {
  added: true,
  value: true,
  movement: true,
  return_10: true,
  return_9: true,
  name: false,
  set: false,
  price: true,
  acquired: true,
} as const satisfies Record<NonNullable<Query["sort"]>, boolean>;
/** Rows with details, or pictures. */
export const views = ["list", "grid"] as const;
export type View = (typeof views)[number];
export type Sort = keyof typeof orders;
export const sorts = Object.keys(orders) as Sort[];

/** What the list shows. It lives in the address, so it survives a reload and can be shared. */
export type CardFilters = {
  q: string;
  collection: string;
  game: string;
  language: (typeof languages)[number] | "";
  /** These three belong to one game, so another game clears them. */
  set: string;
  rarity: string;
  artwork: string;
  state: (typeof states)[number] | "";
  price: (typeof priceStates)[number] | "";
  cost: (typeof costStates)[number] | "";
  /** The least profit at PSA 9 and at PSA 10, in percent. A card has to reach both. */
  nine: string;
  ten: string;
  /** Also a profit at a price that is not sure. It only says something with a least profit. */
  unsure: "yes" | "";
  sort: Sort;
  view: View;
  page: number;
};

export const noFilters: CardFilters = {
  q: "",
  collection: "",
  game: "",
  language: "",
  set: "",
  rarity: "",
  artwork: "",
  state: "",
  price: "",
  cost: "",
  nine: "",
  ten: "",
  unsure: "",
  sort: "added",
  view: "list",
  page: 1,
};

function oneOf<T extends string>(allowed: readonly T[], value: string | null): T | undefined {
  return allowed.find((item) => item === value);
}

/** What somebody typed as a percentage, or nothing. The API takes -100% to 100,000%. */
export function toPercent(text: string | null): string {
  const plain = (text ?? "").replace(/[\s%]/g, "").replace(",", ".");
  if (!/^-?\d{1,9}(\.\d{1,2})?$/.test(plain)) return "";
  return String(Math.min(100_000, Math.max(-100, Number(plain))));
}

export function parseFilters(params: Pick<URLSearchParams, "get">): CardFilters {
  const page = Number(params.get("page"));
  return {
    q: params.get("q")?.slice(0, 100) ?? "",
    collection: params.get("collection") ?? "",
    game: params.get("game") ?? "",
    language: oneOf(languages, params.get("language")) ?? "",
    set: params.get("set")?.slice(0, 160) ?? "",
    rarity: params.get("rarity")?.slice(0, 60) ?? "",
    artwork: params.get("artwork")?.slice(0, 60) ?? "",
    state: oneOf(states, params.get("state")) ?? "",
    price: oneOf(priceStates, params.get("price")) ?? "",
    cost: oneOf(costStates, params.get("cost")) ?? "",
    nine: toPercent(params.get("nine")),
    ten: toPercent(params.get("ten")),
    unsure: oneOf(["yes"], params.get("unsure")) ?? "",
    sort: oneOf(sorts, params.get("sort")) ?? "added",
    view: oneOf(views, params.get("view")) ?? "list",
    page: Number.isInteger(page) && page > 0 ? page : 1,
  };
}

/** The address for these filters, without the ones that are at their default. */
export function toAddress(filters: CardFilters): string {
  const params = new URLSearchParams();
  for (const [name, value] of Object.entries(filters)) {
    if (value !== noFilters[name as keyof CardFilters]) params.set(name, String(value));
  }
  const text = params.toString();
  return text ? `/cards?${text}` : "/cards";
}

/** Which cards are shown, without their order. */
export function toConditions(filters: CardFilters) {
  const { q, collection, game, language, set, rarity, artwork, state, price, cost } = filters;
  const { nine, ten, unsure } = filters;
  const fraction = (percent: string) => (percent ? String(Number(percent) / 100) : undefined);
  return {
    q,
    collection: collection || undefined,
    game: game || undefined,
    language: language || undefined,
    set: set || undefined,
    rarity: rarity || undefined,
    artwork: artwork || undefined,
    state: state || undefined,
    price: price || undefined,
    cost: cost || undefined,
    min_return_9: fraction(nine),
    min_return_10: fraction(ten),
    with_unsure: (unsure === "yes" && (nine || ten) !== "") || undefined,
  };
}

export function toQuery(filters: CardFilters): Query {
  const { sort } = filters;
  return { ...toConditions(filters), sort, descending: orders[sort] };
}

/** The grades that the list is filtered or ordered by, so that a small screen shows them too. */
export function gradesInUse({ nine, ten, sort }: CardFilters): readonly (9 | 10)[] {
  const used = { 9: nine !== "" || sort === "return_9", 10: ten !== "" || sort === "return_10" };
  return ([9, 10] as const).filter((grade) => used[grade]);
}

/** How many of the lists below the search leave something out. */
export function countLimits(filters: CardFilters): number {
  const { collection, game, language, set, rarity, artwork, state, price, cost } = filters;
  const profit = filters.nine || filters.ten;
  return [collection, game, language, set, rarity, artwork, state, price, cost, profit].filter(
    Boolean,
  ).length;
}

export function isFiltered(filters: CardFilters): boolean {
  return filters.q !== "" || countLimits(filters) > 0;
}
