import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";

export type Found = components["schemas"]["FoundOut"];
export type WantedGrade = "raw" | "9" | "10";

const AN_HOUR = 60 * 60 * 1000;

/** What this server has a key for. */
export const lookups = queryOptions({
  queryKey: ["lookups"],
  queryFn: () => unwrap(api.GET("/api/v1/lookups")),
  staleTime: AN_HOUR,
});

export const lookup = (cardId: string, source: string, grade: WantedGrade) =>
  queryOptions({
    queryKey: ["lookups", cardId, source, grade],
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/cards/{card_id}/lookups/{source}", {
          params: { path: { card_id: cardId, source }, query: { grade } },
        }),
      ),
    staleTime: AN_HOUR,
    // Each attempt counts against what the source allows.
    retry: false,
  });

export const certificate = (cardId: string) =>
  queryOptions({
    queryKey: ["lookups", cardId, "certificate"],
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/cards/{card_id}/certificate", { params: { path: { card_id: cardId } } }),
      ),
    staleTime: AN_HOUR,
    retry: false,
  });
