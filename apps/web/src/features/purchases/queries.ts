import { queryOptions, type QueryClient } from "@tanstack/react-query";
import { cardsKey } from "@/features/cards/queries";
import { api, unwrap } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import { PAGE_SIZE, toConditions, type MissingFilters } from "./filters";

export type MissingRow = components["schemas"]["MissingRow"];
export type NewPurchase = components["schemas"]["NewPurchase"];
export type Purchase = components["schemas"]["PurchaseOut"];

const purchasesKey = [...cardsKey, "purchases"] as const;
const missingKey = [...purchasesKey, "missing"] as const;

/** Loaded once: a line must not disappear or move while somebody types in the next one. */
export const missingPage = (filters: MissingFilters) =>
  queryOptions({
    queryKey: [...missingKey, filters],
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/purchases/missing", {
          params: { query: { ...toConditions(filters), limit: PAGE_SIZE, offset: filters.from } },
        }),
      ),
    gcTime: 0,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
  });

export const latestPurchases = queryOptions({
  queryKey: [...purchasesKey, "latest"],
  queryFn: () => unwrap(api.GET("/api/v1/purchases")),
});

export const purchaseOf = (cardId: string) =>
  queryOptions({
    queryKey: [...purchasesKey, "of-card", cardId],
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/purchases/of-card/{card_id}", { params: { path: { card_id: cardId } } }),
      ),
  });

export const purchasePreview = (body: NewPurchase) =>
  queryOptions({
    queryKey: ["purchase-preview", body],
    queryFn: () => unwrap(api.POST("/api/v1/purchases/preview", { body })),
    placeholderData: (previous) => previous,
    gcTime: 0,
    retry: false,
  });

/** Everything that shows a cost, except the list that is being filled in. */
export const refreshOthers = (client: QueryClient) =>
  client.invalidateQueries({
    queryKey: cardsKey,
    predicate: ({ queryKey }) => !missingKey.every((part, index) => queryKey[index] === part),
  });

export const reloadMissing = (client: QueryClient) => client.resetQueries({ queryKey: missingKey });
