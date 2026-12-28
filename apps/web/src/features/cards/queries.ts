import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "@/lib/api/client";
import type { paths } from "@/lib/api/schema";
import type { CardFilters } from "./filters";
import { PAGE_SIZE, toQuery } from "./filters";

/** Everything below `cards` is stale after any change to a card. */
export const cardsKey = ["cards"] as const;

export const cardPage = (filters: CardFilters) =>
  queryOptions({
    queryKey: [...cardsKey, "page", filters],
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/cards", {
          params: {
            query: {
              ...toQuery(filters),
              limit: PAGE_SIZE,
              offset: (filters.page - 1) * PAGE_SIZE,
            },
          },
        }),
      ),
    // Keep showing the old page while the next one loads.
    placeholderData: (previous) => previous,
  });

export const cardDetails = (id: string) =>
  queryOptions({
    queryKey: [...cardsKey, "one", id],
    queryFn: () =>
      unwrap(api.GET("/api/v1/cards/{card_id}", { params: { path: { card_id: id } } })),
  });

export const cardPrice = (id: string) =>
  queryOptions({
    queryKey: [...cardsKey, "price", id],
    queryFn: () =>
      unwrap(api.GET("/api/v1/cards/{card_id}/price", { params: { path: { card_id: id } } })),
  });

export const cardTarget = (id: string) =>
  queryOptions({
    queryKey: [...cardsKey, "target", id],
    queryFn: () =>
      unwrap(api.GET("/api/v1/cards/{card_id}/target", { params: { path: { card_id: id } } })),
  });

export const cardSales = (id: string) =>
  queryOptions({
    queryKey: [...cardsKey, "sales", id],
    queryFn: () =>
      unwrap(api.GET("/api/v1/cards/{card_id}/sales", { params: { path: { card_id: id } } })),
  });

/** Which part of the collection the dashboard looks at. */
export type Part = NonNullable<paths["/api/v1/portfolio"]["get"]["parameters"]["query"]>;

export const portfolio = (part: Part = {}) =>
  queryOptions({
    queryKey: [...cardsKey, "portfolio", part],
    queryFn: () => unwrap(api.GET("/api/v1/portfolio", { params: { query: part } })),
    placeholderData: (previous) => previous,
  });

export const collectionList = queryOptions({
  queryKey: ["collections"],
  queryFn: () => unwrap(api.GET("/api/v1/collections")),
});

export const gameList = queryOptions({
  queryKey: ["games"],
  queryFn: () => unwrap(api.GET("/api/v1/catalog/games")),
  staleTime: Infinity,
});

/** What the cards of a game have, to filter by. */
export const cardValues = (game: string) =>
  queryOptions({
    queryKey: [...cardsKey, "values", game],
    queryFn: () => unwrap(api.GET("/api/v1/cards/values", { params: { query: { game } } })),
  });

export const setList = (game: string) =>
  queryOptions({
    queryKey: [...cardsKey, "sets", game],
    queryFn: () => unwrap(api.GET("/api/v1/catalog/sets", { params: { query: { game } } })),
  });
