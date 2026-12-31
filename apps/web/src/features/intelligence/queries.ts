import { queryOptions } from "@tanstack/react-query";
import { cardsKey } from "@/features/cards/queries";
import { api, unwrap } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import { toQuery, type Choices } from "./choices";

export type Found = components["schemas"]["MarketIntelligence"];
export type Assessed = components["schemas"]["AssessedRow"];
export type Closed = components["schemas"]["ClosedGate"];
export type GradingRange = components["schemas"]["GradingRangeRow"];
export type Evidence = components["schemas"]["CardEvidence"];
export type Sale = components["schemas"]["SaleRow"];
export type Model = components["schemas"]["ModelRow"];
export type Market = components["schemas"]["MarketRow"];
export type Ready = components["schemas"]["ReadyRow"];
export type Printing = components["schemas"]["RankedPrinting"];

const key = [...cardsKey, "market-intelligence"] as const;

/** The prices change a few times a day, and the costs of the user at any time. */
export const marketIntelligence = (choices: Choices) =>
  queryOptions({
    queryKey: [...key, choices],
    queryFn: () =>
      unwrap(api.GET("/api/v1/market-intelligence", { params: { query: toQuery(choices) } })),
    placeholderData: (previous) => previous,
  });

export const cardEvidence = (id: string) =>
  queryOptions({
    queryKey: [...key, "card", id],
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/market-intelligence/cards/{product_id}", {
          params: { path: { product_id: id } },
        }),
      ),
  });
