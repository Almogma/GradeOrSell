import { queryOptions } from "@tanstack/react-query";
import { alertsKey } from "@/features/alerts/queries";
import { api, unwrap } from "@/lib/api/client";

export const dailySummary = queryOptions({
  queryKey: [...alertsKey, "daily-summary"],
  queryFn: () => unwrap(api.GET("/api/v1/daily-summary")),
});
