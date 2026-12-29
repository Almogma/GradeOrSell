import { queryOptions } from "@tanstack/react-query";
import { cardsKey } from "@/features/cards/queries";
import { api, unwrap } from "@/lib/api/client";
import { toQuery, type SellFilters } from "./worth-filters";

export const SOLD_PER_PAGE = 50;

export const soldPage = (page: number) =>
  queryOptions({
    queryKey: [...cardsKey, "sold", "page", page],
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/sold", {
          params: { query: { limit: SOLD_PER_PAGE, offset: (page - 1) * SOLD_PER_PAGE } },
        }),
      ),
    placeholderData: (previous) => previous,
  });

export const soldCard = (id: string) =>
  queryOptions({
    queryKey: [...cardsKey, "sold", "one", id],
    queryFn: () => unwrap(api.GET("/api/v1/sold/{card_id}", { params: { path: { card_id: id } } })),
  });

/** Ungraded cards to think of selling. Grading answers arrive by themselves and move them. */
export const worthSelling = (filters: SellFilters) =>
  queryOptions({
    queryKey: [...cardsKey, "worth-selling", filters],
    queryFn: () =>
      unwrap(api.GET("/api/v1/worth-selling", { params: { query: toQuery(filters) } })),
    placeholderData: (previous) => previous,
    refetchInterval: 5 * 60_000,
  });

/** The words and the price of an offer, to copy into eBay by hand. */
export const cardListing = (id: string) =>
  queryOptions({
    queryKey: [...cardsKey, "listing", id],
    queryFn: () =>
      unwrap(api.GET("/api/v1/cards/{card_id}/listing", { params: { path: { card_id: id } } })),
  });
