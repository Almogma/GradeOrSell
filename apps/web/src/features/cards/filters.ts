import type { paths } from "@/lib/api/schema";
import { languages } from "./options";

type Query = NonNullable<paths["/api/v1/cards"]["get"]["parameters"]["query"]>;

export const PAGE_SIZE = 50;
export const states = ["raw", "graded", "sealed"] as const;
export const priceStates = ["priced", "review", "missing"] as const;

/** Each order has one useful direction, so the user picks a meaning and not a direction. */
const orders = {
  added: true,
  value: true,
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
  state: (typeof states)[number] | "";
  price: (typeof priceStates)[number] | "";
  sort: Sort;
  view: View;
  page: number;
};

export const noFilters: CardFilters = {
  q: "",
  collection: "",
  game: "",
  language: "",
  state: "",
  price: "",
  sort: "added",
  view: "list",
  page: 1,
};

function oneOf<T extends string>(allowed: readonly T[], value: string | null): T | undefined {
  return allowed.find((item) => item === value);
}

export function parseFilters(params: Pick<URLSearchParams, "get">): CardFilters {
  const page = Number(params.get("page"));
  return {
    q: params.get("q")?.slice(0, 100) ?? "",
    collection: params.get("collection") ?? "",
    game: params.get("game") ?? "",
    language: oneOf(languages, params.get("language")) ?? "",
    state: oneOf(states, params.get("state")) ?? "",
    price: oneOf(priceStates, params.get("price")) ?? "",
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
export function toConditions({ q, collection, game, language, state, price }: CardFilters) {
  return {
    q,
    collection: collection || undefined,
    game: game || undefined,
    language: language || undefined,
    state: state || undefined,
    price: price || undefined,
  };
}

export function toQuery(filters: CardFilters): Query {
  const { sort } = filters;
  return { ...toConditions(filters), sort, descending: orders[sort] };
}

/** How many of the lists below the search leave something out. */
export function countLimits({ collection, game, language, state, price }: CardFilters): number {
  return [collection, game, language, state, price].filter(Boolean).length;
}

export function isFiltered(filters: CardFilters): boolean {
  return filters.q !== "" || countLimits(filters) > 0;
}
