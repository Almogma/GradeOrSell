"use client";

import { useQuery } from "@tanstack/react-query";
import { CircleCheck, CircleDashed, CircleX, Clock, TriangleAlert } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { useLanguageName } from "@/features/cards/describe";
import { api, unwrap, type Integrations, type Source } from "@/lib/api/client";

const looks = {
  working: { icon: CircleCheck, tone: "text-good" },
  waiting: { icon: Clock, tone: "text-muted" },
  off: { icon: CircleDashed, tone: "text-muted" },
  late: { icon: TriangleAlert, tone: "text-danger" },
  failing: { icon: CircleX, tone: "text-danger" },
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
    <section aria-labelledby="sources-title" className="mt-12">
      <h2 id="sources-title" className="label-type mb-4 text-xl">
        {t("sources")}
      </h2>
      {found.isPending && <Skeleton className="h-40" />}
      {found.isError && <ErrorNotice error={found.error} onRetry={() => void found.refetch()} />}
      {found.data && (
        <>
          <ul className="grid gap-4 md:grid-cols-2">
            {found.data.sources.map((source) => (
              <SourceCard key={source.key} source={source} />
            ))}
          </ul>
          {found.data.coverage.length > 0 && <Coverage coverage={found.data.coverage} />}
        </>
      )}
    </section>
  );
}

/** Which words belong to which kind of data. */
const words = {
  prices: { title: "sourcePrices", turnOn: "turnOnPrices", records: "productCount" },
  exchange_rates: { title: "sourceRates", turnOn: "turnOnRates", records: "rateCount" },
  graded_sales: { title: "sourceSales", turnOn: "turnOnSales", records: null },
} as const;

function SourceCard({ source }: { source: Source }) {
  const t = useTranslations("system");
  const format = useFormatter();
  const { icon: Icon, tone } = looks[source.state];
  const { delivered_at: delivered, past_days: past } = source;
  const { title, turnOn, records } = words[source.kind];
  return (
    <li className="rounded-xl border border-line bg-surface p-5">
      <h3 className="font-semibold">
        <bdi>{source.name}</bdi>
      </h3>
      <p className="text-sm text-muted">{t(title)}</p>
      <p className="mt-3 flex items-center gap-2 font-semibold">
        <Icon size={18} className={tone} aria-hidden="true" />
        {t(`source_${source.state}`)}
      </p>
      <ul className="mt-2 grid gap-1 text-sm text-muted">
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
    <div className="mt-4 rounded-xl border border-line bg-surface p-5">
      <h3 className="font-semibold">{t("coverage")}</h3>
      <p className="text-sm text-muted">{t("coverageNote")}</p>
      <ul className="mt-4 grid gap-4">
        {coverage.map((group) => (
          <li key={`${group.game} ${group.language}`}>
            <span className="flex flex-wrap justify-between gap-x-4 text-sm">
              <span>
                <bdi className="font-semibold">{group.game}</bdi>{" "}
                <bdi className="text-muted">{language(group.language)}</bdi>
              </span>
              <span>
                {t("covered", { priced: group.priced, copies: group.copies })}{" "}
                <bdi className="text-muted">
                  {format.number(group.priced / group.copies, { style: "percent" })}
                </bdi>
              </span>
            </span>
            <span aria-hidden="true" className="mt-1.5 block rounded-sm bg-raised">
              <span
                className="block h-2 rounded-e-sm bg-control"
                style={{ width: `${(group.priced / group.copies) * 100}%` }}
              />
            </span>
            {group.review > 0 && (
              <span className="text-sm text-muted">{t("toReview", { count: group.review })}</span>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
