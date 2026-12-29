import type { paths } from "@/lib/api/schema";

type Query = NonNullable<paths["/api/v1/worth-selling"]["get"]["parameters"]["query"]>;
type State = NonNullable<Query["state"]>;

export const PAGE_SIZE = 25;
/** From what to act on to what is not known. */
export const states = [
  "sell",
  "consider",
  "keep",
  "check",
  "grade",
  "open",
  "too_little",
  "unknown",
] as const satisfies readonly State[];
export const sorts = ["net", "falling", "high"] as const satisfies Query["sort"][];
/** What one sale has to leave, in the user's currency. */
export const leasts = ["5", "10", "25", "50", "100"] as const;

/** Kept in the address, like the filters of the other lists. No state is sell and consider. */
export type SellFilters = {
  q: string;
  game: string;
  collection: string;
  state: State | "";
  least: (typeof leasts)[number] | "";
  sort: (typeof sorts)[number];
  page: number;
};

export const noFilters: SellFilters = {
  q: "",
  game: "",
  collection: "",
  state: "",
  least: "",
  sort: "net",
  page: 1,
};

export function parseFilters(params: Pick<URLSearchParams, "get">): SellFilters {
  const page = Number(params.get("page"));
  return {
    q: params.get("q") ?? "",
    game: params.get("game") ?? "",
    collection: params.get("collection") ?? "",
    state: states.find((item) => item === params.get("state")) ?? "",
    least: leasts.find((item) => item === params.get("least")) ?? "",
    sort: sorts.find((item) => item === params.get("sort")) ?? noFilters.sort,
    page: Number.isInteger(page) && page > 0 ? page : 1,
  };
}

export function toAddress(filters: SellFilters): string {
  const chosen = Object.entries(filters).filter(
    ([name, value]) => value !== noFilters[name as keyof SellFilters],
  );
  const query = new URLSearchParams(chosen.map(([name, value]) => [name, String(value)]));
  return chosen.length > 0 ? `/worth-selling?${query}` : "/worth-selling";
}

export function toQuery({ q, game, collection, state, least, sort, page }: SellFilters): Query {
  return {
    sort,
    limit: PAGE_SIZE,
    offset: (page - 1) * PAGE_SIZE,
    ...(q && { q }),
    ...(game && { game }),
    ...(collection && { collection }),
    ...(state && { state }),
    ...(least && { min_net: least }),
  };
}
