import type { paths } from "@/lib/api/schema";

type Query = NonNullable<paths["/api/v1/worth-buying"]["get"]["parameters"]["query"]>;
type Verdict = NonNullable<Query["verdict"]>;

export const PAGE_SIZE = 25;
export const verdicts = [
  "buy",
  "bid",
  "too_new",
  "flood",
  "unsure",
  "no",
] as const satisfies readonly Verdict[];
export const sorts = ["return", "profit", "chance"] as const satisfies Query["sort"][];
/** The dearest raw card to show, in the user's currency. */
export const budgets = ["25", "50", "100", "250", "500"] as const;
/** Of PSA's rate of tens, what a copy that is bought is given. */
export const shares = ["0.4", "0.5", "0.6", "0.7", "0.8", "1"] as const;
/** What has to be won on everything that is paid. */
export const returns = ["0.1", "0.25", "0.5", "0.75", "1"] as const;

/** Kept in the address, like the filters of the other lists. No verdict is buy and bid. */
export type BuyFilters = {
  q: string;
  game: string;
  verdict: Verdict | "";
  budget: (typeof budgets)[number] | "";
  share: (typeof shares)[number];
  least: (typeof returns)[number];
  sort: (typeof sorts)[number];
  page: number;
};

export const noFilters: BuyFilters = {
  q: "",
  game: "",
  verdict: "",
  budget: "",
  share: "0.6",
  least: "0.5",
  sort: "return",
  page: 1,
};

export function parseFilters(params: Pick<URLSearchParams, "get">): BuyFilters {
  const page = Number(params.get("page"));
  const one = <T extends string, D extends string>(name: string, all: readonly T[], usual: D) =>
    all.find((item) => item === params.get(name)) ?? usual;
  return {
    q: params.get("q") ?? "",
    game: params.get("game") ?? "",
    verdict: one("verdict", verdicts, ""),
    budget: one("budget", budgets, ""),
    share: one("share", shares, noFilters.share),
    least: one("least", returns, noFilters.least),
    sort: one("sort", sorts, noFilters.sort),
    page: Number.isInteger(page) && page > 0 ? page : 1,
  };
}

export function toAddress(filters: BuyFilters): string {
  const chosen = Object.entries(filters).filter(
    ([name, value]) => value !== noFilters[name as keyof BuyFilters],
  );
  const query = new URLSearchParams(chosen.map(([name, value]) => [name, String(value)]));
  return chosen.length > 0 ? `/worth-buying?${query}` : "/worth-buying";
}

export function toQuery(filters: BuyFilters): Query {
  const { q, game, verdict, budget, share, least, sort, page } = filters;
  return {
    sort,
    share_of_rate: share,
    least_return: least,
    limit: PAGE_SIZE,
    offset: (page - 1) * PAGE_SIZE,
    ...(q && { q }),
    ...(game && { game }),
    ...(verdict && { verdict }),
    ...(budget && { max_price: budget }),
  };
}
