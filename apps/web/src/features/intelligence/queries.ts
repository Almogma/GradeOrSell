import { queryOptions } from "@tanstack/react-query";
import { cardsKey } from "@/features/cards/queries";
import { api, unwrap } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import { toQuery, type Choices } from "./choices";

export type Found = components["schemas"]["MarketIntelligence"];
export type Opportunity = components["schemas"]["OpportunityRow"];
export type Graded = components["schemas"]["IfGraded"];
export type Ready = components["schemas"]["ReadyRow"];
export type Mover = components["schemas"]["MoverRow"];
export type Printing = components["schemas"]["RankedPrinting"];

/** The ranking changes a few times a day, and the costs of the user at any time. */
export const marketIntelligence = (choices: Choices) =>
  queryOptions({
    queryKey: [...cardsKey, "market-intelligence", choices],
    queryFn: () =>
      unwrap(api.GET("/api/v1/market-intelligence", { params: { query: toQuery(choices) } })),
    placeholderData: (previous) => previous,
  });
