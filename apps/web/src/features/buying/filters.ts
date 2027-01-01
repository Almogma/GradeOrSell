import type { paths } from "@/lib/api/schema";

type Query = NonNullable<paths["/api/v1/worth-buying"]["get"]["parameters"]["query"]>;

export const PAGE_SIZE = 25;
export const sorts = ["average", "near", "gain", "profit"] as const satisfies Query["sort"][];
/** Empty: every card whose price is sure. */
export const kinds = ["average", "unsure"] as const;
/** The dearest raw card to show, in the user's currency. */
export const budgets = ["25", "50", "100", "250", "500", "1000"] as const;
/** Of PSA's rate of tens, what a copy that is bought is given. */
export const shares = ["0.4", "0.5", "0.6", "0.7", "0.8", "1"] as const;
/** What a PSA 10 has to bring on everything that is paid, in percent. */
export const scale = { min: 50, max: 500, step: 25 } as const;

/** Kept in the address, like the filters of the other lists. */
export type BuyFilters = {
  q: string;
  game: string;
  gain: number;
  kind: (typeof kinds)[number] | "";
  budget: (typeof budgets)[number] | "";
  /** Empty: by the user's own results, or as assumed while there are too few. */
  share: (typeof shares)[number] | "";
  /** Empty: the usual one, see `sortOf`. */
  sort: (typeof sorts)[number] | "";
  page: number;
};

export const noFilters: BuyFilters = {
  q: "",
  game: "",
  gain: scale.min,
  kind: "",
  budget: "",
  share: "",
  sort: "",
  page: 1,
};

export function parseFilters(params: Pick<URLSearchParams, "get">): BuyFilters {
  const page = Number(params.get("page"));
  const gain = Number(params.get("gain"));
  const one = <T extends string, D extends string>(name: string, all: readonly T[], usual: D) =>
    all.find((item) => item === params.get(name)) ?? usual;
  return {
    q: params.get("q") ?? "",
    game: params.get("game") ?? "",
    gain: Number.isInteger(gain) && gain >= scale.min && gain <= scale.max ? gain : noFilters.gain,
    kind: one("kind", kinds, ""),
    budget: one("budget", budgets, ""),
    share: one("share", shares, ""),
    sort: one("sort", sorts, ""),
    page: Number.isInteger(page) && page > 0 ? page : 1,
  };
}

/**
 * The best cards stay the best ones however much is asked for, so the first ones on the page would
 * never change. Whoever moves the scale first sees the cards next to the chosen profit instead.
 */
export function sortOf({ sort, gain }: Pick<BuyFilters, "sort" | "gain">) {
  return sort || (gain > scale.min ? "near" : "average");
}

export function toAddress(filters: BuyFilters): string {
  const chosen = Object.entries(filters).filter(
    ([name, value]) => value !== noFilters[name as keyof BuyFilters],
  );
  const query = new URLSearchParams(chosen.map(([name, value]) => [name, String(value)]));
  return chosen.length > 0 ? `/worth-buying?${query}` : "/worth-buying";
}

export function toQuery(filters: BuyFilters): Query {
  const { q, game, gain, kind, budget, share, page } = filters;
  return {
    sort: sortOf(filters),
    least_gain: String(gain / 100),
    limit: PAGE_SIZE,
    offset: (page - 1) * PAGE_SIZE,
    ...(share && { share_of_rate: share }),
    ...(q && { q }),
    ...(game && { game }),
    ...(kind === "average" && { pays_on_average: true }),
    ...(kind === "unsure" && { with_unsure: true }),
    ...(budget && { max_price: budget }),
  };
}
