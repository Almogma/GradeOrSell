import { queryOptions } from "@tanstack/react-query";
import { cardsKey } from "@/features/cards/queries";
import { api, unwrap } from "@/lib/api/client";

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

/** How far collecting is, with the printings that wait for a choice. */
export const gradedSales = (limit: number, offset = 0) =>
  queryOptions({
    queryKey: [...cardsKey, "graded-sales", "all", limit, offset],
    queryFn: () =>
      unwrap(api.GET("/api/v1/graded-sales", { params: { query: { limit, offset } } })),
    placeholderData: (previous) => previous,
  });
