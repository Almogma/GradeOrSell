import { queryOptions } from "@tanstack/react-query";
import { cardsKey } from "@/features/cards/queries";
import { api, unwrap } from "@/lib/api/client";

export const ownedSets = (game: string) =>
  queryOptions({
    queryKey: [...cardsKey, "owned-sets", game],
    queryFn: () => unwrap(api.GET("/api/v1/checklists/sets", { params: { query: { game } } })),
  });

export const checklist = (query: { game: string; language: string; name: string }) =>
  queryOptions({
    queryKey: [...cardsKey, "checklist", query],
    queryFn: () => unwrap(api.GET("/api/v1/checklists/set", { params: { query } })),
  });
