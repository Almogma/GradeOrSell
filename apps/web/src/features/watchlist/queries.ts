import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";

export type Watch = components["schemas"]["WatchOut"];
export type NewWatch = components["schemas"]["NewWatch"];
export type MarketCard = components["schemas"]["MarketCardOut"];
export type PriceNow = components["schemas"]["PriceNow"];

export const watchKey = ["watchlist"] as const;

export const watchlist = queryOptions({
  queryKey: [...watchKey, "list"],
  queryFn: () => unwrap(api.GET("/api/v1/watchlist")),
});

/** Cards of the market by name, number or set. */
export const marketCards = (words: string) =>
  queryOptions({
    queryKey: [...watchKey, "cards", words],
    queryFn: () => unwrap(api.GET("/api/v1/watchlist/cards", { params: { query: { q: words } } })),
    enabled: words.length > 1,
  });
