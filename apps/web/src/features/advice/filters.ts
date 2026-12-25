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
export const sorts = ["score", "gain", "return", "needed", "value"] as const satisfies Sort[];

/** Kept in the address, like the filters of the card list. */
export type AdviceFilters = {
  category: Category | "";
  game: string;
  collection: string;
  min_gain: string;
  max_loss: string;
  sort: Sort;
  page: number;
};

export const noFilters: AdviceFilters = {
  category: "",
  game: "",
  collection: "",
  min_gain: "",
  max_loss: "",
  sort: "score",
  page: 1,
};

const AMOUNT = /^\d{1,11}(\.\d{1,4})?$/;
/** A comma is a decimal sign too. Anything that is not an amount means no filter. */
export const amount = (text: string | null) => {
  const plain = (text ?? "").trim().replace(",", ".");
  return AMOUNT.test(plain) ? plain : "";
};

export function parseFilters(params: Pick<URLSearchParams, "get">): AdviceFilters {
  const page = Number(params.get("page"));
  return {
    category: categories.find((item) => item === params.get("category")) ?? "",
    game: params.get("game") ?? "",
    collection: params.get("collection") ?? "",
    min_gain: amount(params.get("min_gain")),
    max_loss: amount(params.get("max_loss")),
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

export function toQuery({ page, sort, ...filters }: AdviceFilters): Query {
  return {
    category: filters.category || undefined,
    game: filters.game || undefined,
    collection: filters.collection || undefined,
    min_gain: filters.min_gain || undefined,
    max_loss: filters.max_loss || undefined,
    sort,
    limit: PAGE_SIZE,
    offset: (page - 1) * PAGE_SIZE,
  };
}
