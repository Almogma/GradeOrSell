"use client";

import { useQuery } from "@tanstack/react-query";
import { useFormatter, useTranslations } from "next-intl";
import { Meter } from "@/components/ui/meter";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { Panel } from "@/components/ui/panel";
import { Status } from "@/components/ui/status";
import { useLanguageName } from "@/features/cards/describe";
import { api, unwrap, type Integrations, type Source } from "@/lib/api/client";

const states = {
  working: "good",
  waiting: "waiting",
  off: "off",
  late: "warn",
  failing: "bad",
} as const;

/** Where outside data comes from, and what is missing because of it. */
export function Sources() {
  const t = useTranslations("system");
  const found = useQuery({
    queryKey: ["system", "integrations"],
    queryFn: () => unwrap(api.GET("/api/v1/admin/integrations")),
    refetchInterval: 30_000,
  });
  return (
    <Panel title={t("sources")} flush>
      {found.isPending && <Skeleton className="h-40 rounded-t-none" />}
      {found.isError && <ErrorNotice error={found.error} onRetry={() => void found.refetch()} />}
      {found.data && (
        <>
          <ul className="divide-y divide-line border-t border-line">
            {found.data.sources.map((source) => (
              <SourceCard key={source.key} source={source} />
            ))}
          </ul>
          {found.data.coverage.length > 0 && <Coverage coverage={found.data.coverage} />}
        </>
      )}
    </Panel>
  );
}

/** Which words belong to which kind of data. */
const words = {
  prices: { title: "sourcePrices", turnOn: "turnOnPrices", records: "productCount" },
  exchange_rates: { title: "sourceRates", turnOn: "turnOnRates", records: "rateCount" },
  raw_sales: { title: "sourceRawSales", turnOn: "turnOnRawSales", records: "saleCount" },
  graded_sales: { title: "sourceSales", turnOn: "turnOnSales", records: null },
} as const;

function SourceCard({ source }: { source: Source }) {
  const t = useTranslations("system");
  const format = useFormatter();
  const { delivered_at: delivered, past_days: past } = source;
  const { title, turnOn, records } = words[source.kind];
  return (
    <li className="flex flex-wrap items-start justify-between gap-x-4 px-4 py-2.5">
      <div className="min-w-0">
        <h3 className="text-sm font-medium">
          <bdi>{source.name}</bdi>
        </h3>
        <p className="text-xs text-muted">{t(title)}</p>
      </div>
      <Status state={states[source.state]}>{t(`source_${source.state}`)}</Status>
      <ul className="mt-1 flex basis-full flex-wrap gap-x-4 gap-y-0.5 text-xs text-muted">
        {source.state === "off" && <li>{t(turnOn)}</li>}
        {source.errors.length > 0 && (
          <li>{t.rich("sourceErrors", { errors: () => <bdi>{source.errors.join(", ")}</bdi> })}</li>
        )}
        {delivered && (
          <li>
            {t("newestData", {
              date: format.dateTime(new Date(delivered), {
                dateStyle: "medium",
                ...(source.kind === "exchange_rates"
                  ? { timeZone: "UTC" }
                  : { timeStyle: "short" }),
              }),
            })}
          </li>
        )}
        {records && source.records !== null && source.records > 0 && (
          <li>{t(records, { count: source.records ?? 0 })}</li>
        )}
        {past && past.filled > 0 && (
          <li>{t("pastDays", { filled: past.filled, wanted: past.wanted })}</li>
        )}
      </ul>
    </li>
  );
}

function Coverage({ coverage }: { coverage: Integrations["coverage"] }) {
  const t = useTranslations("system");
  const format = useFormatter();
  const language = useLanguageName();
  return (
    <div className="border-t border-line p-4">
      <h3 className="text-sm font-medium">{t("coverage")}</h3>
      <p className="text-xs text-muted">{t("coverageNote")}</p>
      <ul className="mt-3 grid gap-3">
        {coverage.map((group) => (
          <li key={`${group.game} ${group.language}`}>
            <span className="flex flex-wrap justify-between gap-x-4 text-sm">
              <span>
                <bdi className="font-medium">{group.game}</bdi>{" "}
                <bdi className="text-muted">{language(group.language)}</bdi>
              </span>
              <span>
                {t("covered", { priced: group.priced, copies: group.copies })}{" "}
                <bdi className="text-muted">
                  {format.number(group.priced / group.copies, { style: "percent" })}
                </bdi>
              </span>
            </span>
            <Meter share={group.priced / group.copies} className="mt-1.5" />
            {group.review > 0 && (
              <span className="text-xs text-muted">{t("toReview", { count: group.review })}</span>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
