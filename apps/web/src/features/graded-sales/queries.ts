import { queryOptions } from "@tanstack/react-query";
import { cardsKey } from "@/features/cards/queries";
import { api, unwrap } from "@/lib/api/client";
import { toQuery, type PriceFilters } from "./price-filters";

/** Whether sales are collected for this printing, and from which entry of the source. */
export const collectedSales = (cardId: string) =>
  queryOptions({
    queryKey: [...cardsKey, "graded-sales", cardId],
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/cards/{card_id}/graded-sales", {
          params: { path: { card_id: cardId } },
        }),
      ),
  });

/** How many copies PSA gave each grade, now and day by day. */
export const cardPopulation = (cardId: string) =>
  queryOptions({
    queryKey: [...cardsKey, "population", cardId],
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/cards/{card_id}/population", { params: { path: { card_id: cardId } } }),
      ),
  });

/** How far collecting is, with the printings that wait for a choice. */
export const gradedSales = (limit: number, offset = 0) =>
  queryOptions({
    queryKey: [...cardsKey, "graded-sales", "all", limit, offset],
    queryFn: () =>
      unwrap(api.GET("/api/v1/graded-sales", { params: { query: { limit, offset } } })),
    placeholderData: (previous) => previous,
  });

export const isWaitingList = (key: readonly unknown[]) =>
  key[1] === "graded-sales" && key[2] === "all";

/** Asked again now and then, because it fills itself while somebody looks. */
export const gradedPrices = (filters: PriceFilters) =>
  queryOptions({
    queryKey: [...cardsKey, "graded-prices", filters],
    queryFn: () =>
      unwrap(api.GET("/api/v1/graded-prices", { params: { query: toQuery(filters) } })),
    placeholderData: (previous) => previous,
    refetchInterval: 5 * 60_000,
  });

/** For the tiles of one page. What cannot be graded has no answer. */
export const pricesOfCards = (ids: string[]) =>
  queryOptions({
    queryKey: [...cardsKey, "graded-prices", "cards", ids],
    queryFn: () =>
      unwrap(api.GET("/api/v1/graded-prices/cards", { params: { query: { ids } } })).then(
        (found) => new Map(found.map((item) => [item.card_id, item])),
      ),
    enabled: ids.length > 0,
  });

export type WorthFilters = { game: string; sort: "return" | "gain" };

/** One raw card against its top grades, by the same rules as the list below. */
export const cardWorth = (cardId: string) =>
  queryOptions({
    queryKey: [...cardsKey, "worth-grading", "card", cardId],
    queryFn: () =>
      unwrap(api.GET("/api/v1/cards/{card_id}/worth", { params: { path: { card_id: cardId } } })),
  });

/** Only the cards that pay after all costs. Fills itself like the prices it rests on. */
export const worthGrading = ({ game, sort }: WorthFilters) =>
  queryOptions({
    queryKey: [...cardsKey, "worth-grading", game, sort],
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/worth-grading", { params: { query: { sort, ...(game && { game }) } } }),
      ),
    placeholderData: (previous) => previous,
    refetchInterval: 5 * 60_000,
  });
