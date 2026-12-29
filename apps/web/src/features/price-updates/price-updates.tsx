"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { RefreshCw } from "lucide-react";
import { useFormatter, useNow, useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { SelectField } from "@/components/ui/field";
import { ErrorNotice } from "@/components/ui/notice";
import { cardsKey } from "@/features/cards/queries";
import { api, unwrap, type PriceUpdates as Updates } from "@/lib/api/client";

const key = ["price-updates"];
const intervals = [1, 3, 6, 12, 24] as const satisfies Updates["every_hours"][];
const ONE_MINUTE = 60_000;

/** That prices come by themselves: when they last did, when they will again, and how often. */
export function PriceUpdates() {
  const t = useTranslations("priceUpdates");
  const format = useFormatter();
  const now = useNow({ updateInterval: ONE_MINUTE });
  const client = useQueryClient();
  const found = useQuery({
    queryKey: key,
    queryFn: () => unwrap(api.GET("/api/v1/price-updates")),
    refetchInterval: ONE_MINUTE,
  });
  const change = useMutation({
    mutationFn: (hours: Updates["every_hours"]) =>
      unwrap(api.PUT("/api/v1/price-updates", { body: { every_hours: hours } })),
    onSuccess: (answer) => client.setQueryData(key, answer),
  });
  const start = useMutation({
    mutationFn: () => unwrap(api.POST("/api/v1/price-updates")),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: key });
      void client.invalidateQueries({ queryKey: cardsKey });
    },
  });
  if (!found.data?.is_on) return null;
  const { last, next, every_hours: every, can_change: canChange } = found.data;
  const nextAt = next && new Date(next);
  return (
    <section
      aria-labelledby="price-updates-title"
      className="mb-6 flex flex-wrap items-end justify-between gap-x-8 gap-y-4 panel p-5"
    >
      <div className="min-w-0 flex-1 basis-72">
        <h2 id="price-updates-title" className="flex items-center gap-2 font-semibold">
          <RefreshCw size={18} aria-hidden="true" className="shrink-0 text-good" />
          {t("title")}
        </h2>
        <p className="mt-1 text-sm text-muted">
          {last ? t("last", { when: format.relativeTime(new Date(last), now) }) : t("never")}{" "}
          {nextAt &&
            t("next", {
              when: format.dateTime(nextAt, {
                hour: "2-digit",
                minute: "2-digit",
                ...(nextAt.toDateString() !== now.toDateString() && {
                  day: "numeric",
                  month: "short",
                }),
              }),
            })}
        </p>
        <p role="status" className="text-sm text-muted">
          {start.isSuccess && t("started")}
        </p>
        <ErrorNotice error={change.error ?? start.error} />
      </div>
      {canChange && (
        <div className="flex flex-wrap items-end gap-3">
          <SelectField
            label={t("every")}
            value={change.isPending ? change.variables : every}
            onChange={(event) =>
              change.mutate(Number(event.target.value) as Updates["every_hours"])
            }
          >
            {intervals.map((hours) => (
              <option key={hours} value={hours}>
                {t("hours", { count: hours })}
              </option>
            ))}
          </SelectField>
          <Button variant="secondary" busy={start.isPending} onClick={() => start.mutate()}>
            {t("now")}
          </Button>
        </div>
      )}
    </section>
  );
}
