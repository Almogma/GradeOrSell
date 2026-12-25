import { queryOptions, useMutation, useQueryClient } from "@tanstack/react-query";
import { cardsKey } from "@/features/cards/queries";
import { api, unwrap, type SubmissionPage } from "@/lib/api/client";

/** Below `cards`, because grades, prices and removed cards all show here. */
const key = [...cardsKey, "submissions"] as const;

export const submissionList = queryOptions({
  queryKey: [...key, "list"],
  queryFn: () => unwrap(api.GET("/api/v1/submissions")),
});

export const ownResults = queryOptions({
  queryKey: [...key, "own-results"],
  queryFn: () => unwrap(api.GET("/api/v1/submissions/own-results")),
});

export const submission = (id: string) =>
  queryOptions({
    queryKey: [...key, "one", id],
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/submissions/{submission_id}", {
          params: { path: { submission_id: id } },
        }),
      ),
  });

export const candidates = (id: string, q: string, budget: string) =>
  queryOptions({
    queryKey: [...key, "one", id, "candidates", q, budget],
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/submissions/{submission_id}/candidates", {
          params: { path: { submission_id: id }, query: { q, budget: budget || undefined } },
        }),
      ),
  });

/** A change that answers with the new page. Everything else about cards is stale after it. */
export function useSubmissionChange<T>(id: string, change: (value: T) => Promise<SubmissionPage>) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: change,
    onSuccess: async (page) => {
      client.setQueryData(submission(id).queryKey, page);
      await client.invalidateQueries({ queryKey: cardsKey });
    },
  });
}
