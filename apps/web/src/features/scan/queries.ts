import { queryOptions } from "@tanstack/react-query";
import { cardsKey } from "@/features/cards/queries";
import { api, unwrap } from "@/lib/api/client";

export const assessmentsKey = (cardId: string) => [...cardsKey, "assessments", cardId] as const;

export const cardAssessments = (cardId: string) =>
  queryOptions({
    queryKey: assessmentsKey(cardId),
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/cards/{card_id}/assessments", { params: { path: { card_id: cardId } } }),
      ),
  });

/** Copies that were graded after they were scanned. */
export const gradedAssessments = queryOptions({
  // Under the cards, because entering a grade on a card changes the answer.
  queryKey: [...cardsKey, "outcomes"],
  queryFn: () => unwrap(api.GET("/api/v1/assessments/outcomes")),
});

/** Ungraded single cards, the only ones that can be assessed. */
export const rawCards = (search: string) =>
  queryOptions({
    queryKey: [...cardsKey, "raw", search],
    queryFn: ({ signal }) =>
      unwrap(
        api.GET("/api/v1/cards", {
          params: {
            query: { q: search, state: "raw", sort: "name", descending: false, limit: 12 },
          },
          signal,
        }),
      ),
    placeholderData: (previous) => previous,
  });
