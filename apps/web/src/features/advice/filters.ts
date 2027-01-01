import { plainAmount } from "@/lib/amounts";
import type { paths } from "@/lib/api/schema";

type Query = NonNullable<paths["/api/v1/opportunities"]["get"]["parameters"]["query"]>;
type Category = NonNullable<Query["category"]>;
type Sort = NonNullable<Query["sort"]>;

export const PAGE_SIZE = 50;
/** From what to act on to what is not known yet. */
export const categories = [
  "strong_grade",
  "grade",
  "conditional_grade",
  "inspect",
  "sell_raw",
  "hold",
  "monitor",
  "insufficient_data",
] as const satisfies readonly Category[];
export const sorts = [
  "score",
  "gain",
  "return",
  "safest",
  "needed",
  "value",
] as const satisfies Sort[];
/** Each is an amount, except the return, which is a percentage. */
export const limits = [
  "min_gain",
  "min_return",
  "max_loss",
  "max_cost",
  "min_value",
  "max_value",
] as const satisfies (keyof Query)[];
type Limits = Record<(typeof limits)[number], string>;

/** Kept in the address, like the filters of the card list. */
export type AdviceFilters = {
  category: Category | "";
  game: string;
  collection: string;
  sort: Sort;
  page: number;
} & Limits;

export const eachLimit = (value: (name: keyof Limits) => string): Limits => ({
  min_gain: value("min_gain"),
  min_return: value("min_return"),
  max_loss: value("max_loss"),
  max_cost: value("max_cost"),
  min_value: value("min_value"),
  max_value: value("max_value"),
});

export const noFilters: AdviceFilters = {
  category: "",
  game: "",
  collection: "",
  ...eachLimit(() => ""),
  sort: "score",
  page: 1,
};

const IS_AMOUNT = /^\d{1,11}(\.\d{1,4})?$/;
/** Anything that is not an amount means no filter. */
export const amount = (text: string | null) => {
  const plain = plainAmount(text ?? "");
  return IS_AMOUNT.test(plain) ? plain : "";
};

export function parseFilters(params: Pick<URLSearchParams, "get">): AdviceFilters {
  const page = Number(params.get("page"));
  return {
    category: categories.find((item) => item === params.get("category")) ?? "",
    game: params.get("game") ?? "",
    collection: params.get("collection") ?? "",
    ...eachLimit((name) => amount(params.get(name))),
    sort: sorts.find((item) => item === params.get("sort")) ?? "score",
    page: Number.isInteger(page) && page > 0 ? page : 1,
  };
}

export function toAddress(filters: AdviceFilters): string {
  const params = new URLSearchParams();
  for (const [name, value] of Object.entries(filters)) {
    if (value !== noFilters[name as keyof AdviceFilters]) params.set(name, String(value));
  }
  const text = params.toString();
  return text ? `/opportunities?${text}` : "/opportunities";
}

export function toQuery({ page, sort, min_return, ...filters }: AdviceFilters): Query {
  const chosen = Object.fromEntries(Object.entries(filters).filter(([, value]) => value !== ""));
  return {
    ...chosen,
    // The API counts in fractions, with four decimals.
    ...(min_return && { min_return: String(Number((Number(min_return) / 100).toFixed(4))) }),
    sort,
    limit: PAGE_SIZE,
    offset: (page - 1) * PAGE_SIZE,
  };
}
