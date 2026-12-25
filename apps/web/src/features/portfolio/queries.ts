import { queryOptions } from "@tanstack/react-query";
import { cardsKey, type Part } from "@/features/cards/queries";
import { api, unwrap } from "@/lib/api/client";

export const periods = [7, 30, 90, 365] as const;
export type Period = (typeof periods)[number];

export const valueOverTime = (days: Period, part: Part) =>
  queryOptions({
    queryKey: [...cardsKey, "value-over-time", days, part],
    queryFn: () =>
      unwrap(api.GET("/api/v1/portfolio/history", { params: { query: { days, ...part } } })),
    placeholderData: (previous) => previous,
  });

export const movers = (days: Period, part: Part) =>
  queryOptions({
    queryKey: [...cardsKey, "movers", days, part],
    queryFn: () =>
      unwrap(api.GET("/api/v1/portfolio/movers", { params: { query: { days, ...part } } })),
    placeholderData: (previous) => previous,
  });
