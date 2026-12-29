"use client";

import { queryOptions, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useFormatter, useTranslations } from "next-intl";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { deviceName } from "@/features/messages/browser-push";
import { api, unwrap, type OpenSession } from "@/lib/api/client";

const sessions = queryOptions({
  queryKey: ["sessions"],
  queryFn: () => unwrap(api.GET("/api/v1/me/sessions")),
});

/** This many are shown at first. A list of years would hide the rest of the page. */
const FIRST = 5;

/** Where the account is signed in, with a way to end each place but this one. */
export function Devices() {
  const t = useTranslations("devices");
  const client = useQueryClient();
  const found = useQuery(sessions);
  const [isLong, setLong] = useState(false);
  const endOthers = useMutation({
    mutationFn: () => unwrap(api.POST("/api/v1/me/sessions/end-others")),
    onSettled: () => client.invalidateQueries({ queryKey: sessions.queryKey }),
  });

  if (found.isPending) return <Skeleton className="h-32" />;
  if (found.isError)
    return <ErrorNotice error={found.error} onRetry={() => void found.refetch()} />;
  return (
    <div className="grid gap-3">
      <ul className="divide-y divide-line rounded-lg border border-line">
        {(isLong ? found.data : found.data.slice(0, FIRST)).map((item) => (
          <Row key={item.id} item={item} />
        ))}
      </ul>
      {!isLong && found.data.length > FIRST && (
        <Button variant="quiet" className="justify-self-start" onClick={() => setLong(true)}>
          {t("showAll", { count: found.data.length })}
        </Button>
      )}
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
    <li className="grid gap-x-3 px-3 py-2 sm:grid-cols-[1fr_auto] sm:items-center">
      <div className="min-w-0">
        <p className="flex flex-wrap items-center gap-2 text-sm font-medium">
          <bdi>{name}</bdi>
          {item.is_current && <Badge tone="good">{t("current")}</Badge>}
        </p>
        <p className="text-xs text-muted">
          {!item.is_current && <>{t("lastUsed", { date: moment(item.last_seen_at) })} · </>}
          {t("signedIn", { date: moment(item.created_at) })}
        </p>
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
