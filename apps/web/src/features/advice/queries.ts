import { queryOptions } from "@tanstack/react-query";
import { cardsKey } from "@/features/cards/queries";
import { api, unwrap } from "@/lib/api/client";
import { toQuery, type AdviceFilters } from "./filters";

export const opportunities = (filters: AdviceFilters) =>
  queryOptions({
    queryKey: [...cardsKey, "opportunities", filters],
    queryFn: () =>
      unwrap(api.GET("/api/v1/opportunities", { params: { query: toQuery(filters) } })),
    placeholderData: (previous) => previous,
  });

export const cardAdvice = (id: string) =>
  queryOptions({
    queryKey: [...cardsKey, "advice", id],
    queryFn: () =>
      unwrap(api.GET("/api/v1/cards/{card_id}/advice", { params: { path: { card_id: id } } })),
  });

export const pastAdvice = (id: string) =>
  queryOptions({
    queryKey: [...cardsKey, "past-advice", id],
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/cards/{card_id}/advice/history", { params: { path: { card_id: id } } }),
      ),
  });

export const usualCosts = queryOptions({
  queryKey: [...cardsKey, "usual-costs"],
  queryFn: () => unwrap(api.GET("/api/v1/grading-costs")),
});
