import { queryOptions } from "@tanstack/react-query";
import { cardsKey } from "@/features/cards/queries";
import { api, unwrap } from "@/lib/api/client";

export const SOLD_PER_PAGE = 50;

export const soldPage = (page: number) =>
  queryOptions({
    queryKey: [...cardsKey, "sold", "page", page],
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/sold", {
          params: { query: { limit: SOLD_PER_PAGE, offset: (page - 1) * SOLD_PER_PAGE } },
        }),
      ),
    placeholderData: (previous) => previous,
  });

export const soldCard = (id: string) =>
  queryOptions({
    queryKey: [...cardsKey, "sold", "one", id],
    queryFn: () => unwrap(api.GET("/api/v1/sold/{card_id}", { params: { path: { card_id: id } } })),
  });
