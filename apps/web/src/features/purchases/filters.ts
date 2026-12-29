import type { paths } from "@/lib/api/schema";

type Query = NonNullable<paths["/api/v1/purchases/missing"]["get"]["parameters"]["query"]>;

export const PAGE_SIZE = 25;
export const states = ["raw", "graded", "sealed"] as const satisfies readonly Query["state"][];

/** Kept in the address, like the filters of the collection. */
export type MissingFilters = {
  q: string;
  collection: string;
  game: string;
  set: string;
  state: (typeof states)[number] | "";
  /** How many lines come before the first one shown. The list gets shorter while it is filled
   * in, so a page number would skip some. */
  from: number;
};

export const noFilters: MissingFilters = {
  q: "",
  collection: "",
  game: "",
  set: "",
  state: "",
  from: 0,
};

export function parseFilters(params: Pick<URLSearchParams, "get">): MissingFilters {
  const from = Number(params.get("from"));
  return {
    q: params.get("q")?.slice(0, 100) ?? "",
    collection: params.get("collection") ?? "",
    game: params.get("game") ?? "",
    set: params.get("set")?.slice(0, 160) ?? "",
    state: states.find((state) => state === params.get("state")) ?? "",
    from: Number.isInteger(from) && from > 0 ? from : 0,
  };
}

export function toAddress(filters: Partial<MissingFilters>): string {
  const params = new URLSearchParams();
  for (const [name, value] of Object.entries(filters)) {
    if (value !== noFilters[name as keyof MissingFilters]) params.set(name, String(value));
  }
  const text = params.toString();
  return text ? `/purchase-prices?${text}` : "/purchase-prices";
}

export function toConditions({ q, collection, game, set, state }: MissingFilters) {
  return {
    q,
    collection: collection || undefined,
    game: game || undefined,
    set: set || undefined,
    state: state || undefined,
  };
}

/** Where the next lines start, when some of those shown got a price and left the list. */
export function nextFrom(from: number, shown: number, filled: number): number {
  return from + shown - filled;
}

export function previousFrom(from: number): number {
  return Math.max(0, from - PAGE_SIZE);
}
