"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useFormatter, useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { ErrorNotice } from "@/components/ui/notice";
import { api, unwrap, type Destination } from "@/lib/api/client";
import { messages } from "./queries";

export function Destinations({ items }: { items: Destination[] }) {
  const t = useTranslations("messages");
  return (
    <section aria-labelledby="destinations">
      <h3 id="destinations" className="mb-2 text-sm font-medium">
        {t("active")}
      </h3>
      <ul className="divide-y divide-line rounded-lg border border-line">
        {items.map((item) => (
          <Row key={item.id} item={item} />
        ))}
      </ul>
    </section>
  );
}

function Row({ item }: { item: Destination }) {
  const t = useTranslations("messages");
  const format = useFormatter();
  const client = useQueryClient();
  const refresh = () => client.invalidateQueries({ queryKey: messages.queryKey });
  const params = { path: { destination_id: item.id } };
  const test = useMutation({
    mutationFn: () => unwrap(api.POST("/api/v1/messages/{destination_id}/test", { params })),
    // Also after a failure: an address that is gone was removed.
    onSettled: refresh,
  });
  const remove = useMutation({
    mutationFn: () => unwrap(api.DELETE("/api/v1/messages/{destination_id}", { params })),
    onSuccess: refresh,
  });
  const name = item.channel === "telegram" ? t("telegram") : item.label || t("device");
  const moment = (value: string) =>
    format.dateTime(new Date(value), { dateStyle: "medium", timeStyle: "short" });
  return (
    <li className="grid gap-3 px-3 py-2.5 sm:grid-cols-[1fr_auto] sm:items-center">
      <div className="min-w-0">
        <p className="wrap-anywhere">
          <bdi>{name}</bdi>
        </p>
        <p role="status" className={item.failed_at ? "text-sm text-danger" : "text-sm text-muted"}>
          {item.failed_at
            ? t("failed", { date: moment(item.failed_at) })
            : test.isSuccess
              ? t("tested")
              : item.last_sent_at
                ? t("lastSent", { date: moment(item.last_sent_at) })
                : t("neverSent")}
        </p>
        <ErrorNotice error={test.error ?? remove.error} />
      </div>
      <div className="flex gap-2">
        <Button variant="secondary" busy={test.isPending} onClick={() => test.mutate()}>
          {t("test")}
        </Button>
        <Button
          variant="quiet"
          aria-label={t("remove", { name })}
          busy={remove.isPending}
          onClick={() => remove.mutate()}
        >
          {t("removeShort")}
        </Button>
      </div>
    </li>
  );
}
