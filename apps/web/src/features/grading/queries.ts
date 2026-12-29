import { queryOptions } from "@tanstack/react-query";
import { cardsKey } from "@/features/cards/queries";
import { api, unwrap, type Scenario } from "@/lib/api/client";

/** It changes only with a new version of the app. */
export const priceList = queryOptions({
  queryKey: ["price-list"],
  queryFn: () => unwrap(api.GET("/api/v1/grading-costs/price-list")),
  staleTime: Infinity,
});

const path = (id: string) => ({ path: { card_id: id } });

export const cardGrading = (id: string) =>
  queryOptions({
    queryKey: [...cardsKey, "grading", id],
    queryFn: () => unwrap(api.GET("/api/v1/cards/{card_id}/grading", { params: path(id) })),
  });

export const gradingPreview = (id: string, scenario: Scenario) =>
  queryOptions({
    queryKey: [...cardsKey, "grading", id, "preview", scenario],
    queryFn: () =>
      unwrap(
        api.POST("/api/v1/cards/{card_id}/grading/preview", { params: path(id), body: scenario }),
      ),
    // The old result stays while the new one is calculated, so numbers do not flicker.
    placeholderData: (previous) => previous,
  });
