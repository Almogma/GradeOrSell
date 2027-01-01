import { queryOptions } from "@tanstack/react-query";
import { api, unwrap, type Alert } from "@/lib/api/client";

export const PAGE_SIZE = 50;
const FIVE_MINUTES = 5 * 60 * 1000;

export const alertsKey = ["alerts"] as const;

export type AlertGroup = "action" | "update";

export type AlertFilters = {
  group: AlertGroup;
  kind: Alert["kind"] | "";
  unread: boolean;
  page: number;
};

export const alertList = ({ group, kind, unread, page }: AlertFilters) =>
  queryOptions({
    queryKey: [...alertsKey, "list", group, kind, unread, page],
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/alerts", {
          params: {
            query: {
              group,
              kind: kind || undefined,
              unread,
              limit: PAGE_SIZE,
              offset: (page - 1) * PAGE_SIZE,
            },
          },
        }),
      ),
    placeholderData: (previous) => previous,
  });

export const unreadAlerts = queryOptions({
  queryKey: [...alertsKey, "unread"],
  queryFn: () => unwrap(api.GET("/api/v1/alerts/unread")),
  refetchInterval: FIVE_MINUTES,
});

export const alertSettings = queryOptions({
  queryKey: [...alertsKey, "settings"],
  queryFn: () => unwrap(api.GET("/api/v1/alerts/settings")),
});
