import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "@/lib/api/client";

export const importsKey = ["imports"] as const;

export const importList = queryOptions({
  queryKey: [...importsKey, "list"],
  queryFn: () => unwrap(api.GET("/api/v1/imports")),
});

const path = (id: string) => ({ params: { path: { job_id: id } } });

export const importJob = (id: string) =>
  queryOptions({
    queryKey: [...importsKey, "one", id],
    queryFn: () => unwrap(api.GET("/api/v1/imports/{job_id}", path(id))),
  });

export const importReview = (id: string) =>
  queryOptions({
    queryKey: [...importsKey, "review", id],
    queryFn: () => unwrap(api.GET("/api/v1/imports/{job_id}/review", path(id))),
    // Cards may have changed on another page, and the numbers must be right.
    staleTime: 0,
  });

export const skippedRows = (id: string) =>
  queryOptions({
    queryKey: [...importsKey, "skipped", id],
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/imports/{job_id}/rows", {
          params: { path: { job_id: id }, query: { status: "problem" } },
        }),
      ),
  });
