import type { paths } from "@/lib/api/schema";

type Query = NonNullable<paths["/api/v1/graded-prices"]["get"]["parameters"]["query"]>;

export const PAGE_SIZE = 25;
export const states = [
  "pays",
  "may_pay",
  "does_not_pay",
  "unknown",
] as const satisfies Query["state"][];
export const sorts = ["gain", "price", "value"] as const satisfies Query["sort"][];

/** Kept in the address, like the filters of the other lists. */
export type PriceFilters = {
  q: string;
  game: string;
  state: (typeof states)[number] | "";
  sort: (typeof sorts)[number];
  page: number;
};

export const noFilters: PriceFilters = { q: "", game: "", state: "", sort: "gain", page: 1 };

export function parseFilters(params: Pick<URLSearchParams, "get">): PriceFilters {
  const page = Number(params.get("page"));
  return {
    q: params.get("q") ?? "",
    game: params.get("game") ?? "",
    state: states.find((item) => item === params.get("state")) ?? "",
    sort: sorts.find((item) => item === params.get("sort")) ?? noFilters.sort,
    page: Number.isInteger(page) && page > 0 ? page : 1,
  };
}

export function toAddress(filters: PriceFilters): string {
  const chosen = Object.entries(filters).filter(
    ([name, value]) => value !== noFilters[name as keyof PriceFilters],
  );
  const query = new URLSearchParams(chosen.map(([name, value]) => [name, String(value)]));
  return chosen.length > 0 ? `/graded-prices?${query}` : "/graded-prices";
}

export function toQuery({ q, game, state, sort, page }: PriceFilters): Query {
  return {
    sort,
    limit: PAGE_SIZE,
    offset: (page - 1) * PAGE_SIZE,
    ...(q && { q }),
    ...(game && { game }),
    ...(state && { state }),
  };
}
