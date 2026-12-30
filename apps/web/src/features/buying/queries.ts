import { queryOptions } from "@tanstack/react-query";
import { cardsKey } from "@/features/cards/queries";
import { api, unwrap } from "@/lib/api/client";
import { toQuery, type BuyFilters } from "./filters";

/** It grows by itself, while the background work looks through one set after another. */
export const worthBuying = (filters: BuyFilters) =>
  queryOptions({
    queryKey: [...cardsKey, "worth-buying", filters],
    queryFn: () => unwrap(api.GET("/api/v1/worth-buying", { params: { query: toQuery(filters) } })),
    placeholderData: (previous) => previous,
    refetchInterval: 5 * 60_000,
  });

/** eBay is asked only when a card is opened, and its answer is dropped soon after it is closed. */
export const offersOf = (id: string) =>
  queryOptions({
    queryKey: ["offers", id],
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/worth-buying/{product_id}/offers", {
          params: { path: { product_id: id } },
        }),
      ),
    staleTime: 5 * 60_000,
    gcTime: 5 * 60_000,
    refetchOnWindowFocus: false,
    // Each attempt counts against what eBay allows.
    retry: false,
  });
