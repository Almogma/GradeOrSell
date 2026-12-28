"use client";

import { queryOptions, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useFormatter, useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { deviceName } from "@/features/messages/browser-push";
import { api, unwrap, type OpenSession } from "@/lib/api/client";

const sessions = queryOptions({
  queryKey: ["sessions"],
  queryFn: () => unwrap(api.GET("/api/v1/me/sessions")),
});

/** Where the account is signed in, with a way to end each place but this one. */
export function Devices() {
  const t = useTranslations("devices");
  const client = useQueryClient();
  const found = useQuery(sessions);
  const endOthers = useMutation({
    mutationFn: () => unwrap(api.POST("/api/v1/me/sessions/end-others")),
    onSettled: () => client.invalidateQueries({ queryKey: sessions.queryKey }),
  });

  if (found.isPending) return <Skeleton className="h-32" />;
  if (found.isError)
    return <ErrorNotice error={found.error} onRetry={() => void found.refetch()} />;
  return (
    <div className="grid gap-6">
      <p className="text-muted">{t("intro")}</p>
      <ul className="divide-y divide-line border-y border-line">
        {found.data.map((item) => (
          <Row key={item.id} item={item} />
        ))}
      </ul>
      {found.data.length > 1 && (
        <div className="grid justify-items-start gap-3">
          <p className="text-sm text-muted">{t("alerts")}</p>
          <ErrorNotice error={endOthers.error} />
          <Button variant="secondary" busy={endOthers.isPending} onClick={() => endOthers.mutate()}>
            {t("endOthers")}
          </Button>
        </div>
      )}
    </div>
  );
}

function Row({ item }: { item: OpenSession }) {
  const t = useTranslations("devices");
  const format = useFormatter();
  const client = useQueryClient();
  const end = useMutation({
    mutationFn: () =>
      unwrap(
        api.DELETE("/api/v1/me/sessions/{session_id}", {
          params: { path: { session_id: item.id } },
        }),
      ),
    // Also after a failure: it may have ended by itself.
    onSettled: () => client.invalidateQueries({ queryKey: sessions.queryKey }),
  });
  const name = deviceName(item.user_agent) || t("unknown");
  const moment = (value: string) =>
    format.dateTime(new Date(value), { dateStyle: "medium", timeStyle: "short" });
  return (
    <li className="grid gap-3 py-4 sm:grid-cols-[1fr_auto] sm:items-center">
      <div className="min-w-0">
        <p>
          <bdi>{name}</bdi>
        </p>
        <p className="text-sm text-muted">
          {item.is_current ? t("current") : t("lastUsed", { date: moment(item.last_seen_at) })}
        </p>
        <p className="text-sm text-muted">{t("signedIn", { date: moment(item.created_at) })}</p>
        <ErrorNotice error={end.error} />
      </div>
      {!item.is_current && (
        <Button
          variant="quiet"
          aria-label={t("endNamed", { name, date: moment(item.last_seen_at) })}
          busy={end.isPending}
          onClick={() => end.mutate()}
        >
          {t("end")}
        </Button>
      )}
    </li>
  );
}
