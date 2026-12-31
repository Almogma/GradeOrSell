"use client";

import { useQuery } from "@tanstack/react-query";
import { useFormatter, useTranslations } from "next-intl";
import { Badge, type Tone } from "@/components/ui/badge";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { PageHeader } from "@/components/ui/page-header";
import { Panel } from "@/components/ui/panel";
import { useDay } from "./assessed";
import { useMarketName } from "./heat";
import { Models } from "./market-view";
import { evidenceOf, Figure, PrintingName, usePercent } from "./printing";
import {
  marketHealth,
  type Assessed,
  type Closed,
  type Health,
  type Job,
  type Workers,
} from "./queries";

type Confidence = Assessed["confidence"];
type Status = Assessed["status"];

const jobTones: Record<Job["state"], Tone> = {
  off: "neutral",
  waiting: "neutral",
  good: "good",
  failing: "danger",
  late: "warn",
};

/** How far the numbers of the market can be trusted, and whether the work behind them is done. */
export function HealthView() {
  const t = useTranslations("health");
  const intelligence = useTranslations("intelligence");
  const found = useQuery(marketHealth);
  const { data } = found;
  return (
    <>
      <PageHeader
        title={t("title")}
        intro={t("intro")}
        crumbs={[{ href: "/market-intelligence", label: intelligence("title") }]}
      />
      {found.isPending && <Skeleton className="h-96" />}
      {found.isError && <ErrorNotice error={found.error} onRetry={() => void found.refetch()} />}
      {data && (
        <div className="grid gap-4">
          <Markets health={data} />
          <Trust trust={data.trust} />
          <Suspicious cards={data.trust.suspicious} />
          {data.workers && <Machinery workers={data.workers} />}
          <Panel title={t("research")} note={t("researchNote")}>
            <Models models={data.research} />
          </Panel>
        </div>
      )}
    </>
  );
}

function Markets({ health }: { health: Health }) {
  const t = useTranslations("health");
  const name = useMarketName();
  const percent = usePercent();
  const format = useFormatter();
  const day = useDay();
  return (
    <Panel title={t("markets")} note={t("marketsNote")} flush>
      {health.markets.length === 0 && (
        <p className="px-4 pb-4 text-sm text-muted">{t("noRanking")}</p>
      )}
      <ul className="divide-y divide-line">
        {health.markets.map((market) => (
          <li key={market.game + market.language} className="grid gap-2 px-4 py-3">
            <h3 className="flex flex-wrap items-center gap-2 font-medium">
              {name(market)}
              {market.is_unusual && <Badge tone="danger">{t("unusual")}</Badge>}
            </h3>
            {market.is_unusual && (
              <p className="text-sm text-pretty text-danger">{t("unusualNote")}</p>
            )}
            <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm sm:grid-cols-4">
              <Figure label={t("pricedOn")}>
                {market.priced_on ? day(market.priced_on) : t("unknown")}
              </Figure>
              <Figure label={t("moved")} note={t("movedNote")}>
                {market.moved === null ? t("unknown") : percent(market.moved)}
              </Figure>
              <Figure label={t("ranked")} note={t("rankedOf", { count: market.considered })}>
                {format.number(market.ranked)}
              </Figure>
              <Figure
                label={t("kept")}
                note={market.compared_on && t("keptNote", { day: day(market.compared_on) })}
              >
                {market.kept === null ? t("unknown") : percent(market.kept)}
              </Figure>
            </dl>
          </li>
        ))}
      </ul>
    </Panel>
  );
}

function Trust({ trust }: { trust: Health["trust"] }) {
  const t = useTranslations("health");
  const intelligence = useTranslations("intelligence");
  return (
    <div className="grid items-start gap-4 lg:grid-cols-2">
      <Panel title={t("trust")} note={t("trustNote", { count: trust.cards })}>
        <div className="grid gap-4 sm:grid-cols-2">
          <Counts
            title={t("confidence")}
            counts={trust.confidence}
            label={(one) => intelligence(`confidence_${one as Confidence}`)}
          />
          <Counts
            title={t("statuses")}
            counts={trust.statuses}
            label={(one) => intelligence(`status_${one as Status}`)}
          />
        </div>
      </Panel>
      <Panel title={t("stopped")} note={t("stoppedNote")}>
        <div className="grid gap-4 sm:grid-cols-2">
          <Counts
            title={t("gates")}
            counts={trust.closed}
            label={(one) => intelligence(`gate_${one as Closed["gate"]}`)}
          />
          <Counts
            title={t("held")}
            counts={trust.held_back}
            label={(one) => intelligence(`held_${one as "worn"}`)}
          />
        </div>
      </Panel>
    </div>
  );
}

function Counts({
  title,
  counts,
  label,
}: {
  title: string;
  counts: Record<string, number>;
  label: (name: string) => string;
}) {
  const t = useTranslations("health");
  const format = useFormatter();
  const rows = Object.entries(counts).toSorted((a, b) => b[1] - a[1]);
  return (
    <section className="text-sm">
      <h3 className="mb-1 font-medium">{title}</h3>
      {rows.length === 0 ? (
        <p className="text-muted">{t("none")}</p>
      ) : (
        <dl className="grid gap-1">
          {rows.map(([name, count]) => (
            <div key={name} className="flex justify-between gap-3">
              <dt className="text-muted">{label(name)}</dt>
              <dd className="tabular-nums">{format.number(count)}</dd>
            </div>
          ))}
        </dl>
      )}
    </section>
  );
}

function Suspicious({ cards }: { cards: Health["trust"]["suspicious"] }) {
  const t = useTranslations("health");
  const intelligence = useTranslations("intelligence");
  return (
    <Panel title={t("suspicious")} note={t("suspiciousNote")} flush>
      {cards.length === 0 ? (
        <p className="px-4 pb-4 text-sm text-muted">{t("suspiciousNone")}</p>
      ) : (
        <ul className="divide-y divide-line">
          {cards.map(({ printing, reason }) => (
            <li key={printing.id} className="px-4 py-3">
              <PrintingName printing={printing} href={evidenceOf(printing)}>
                <p className="text-sm text-warn">{intelligence(`reason_${reason as "jumped"}`)}</p>
              </PrintingName>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

function Machinery({ workers }: { workers: Workers }) {
  const t = useTranslations("health");
  const format = useFormatter();
  const time = (moment: string | null) =>
    moment ? format.dateTime(new Date(moment), { dateStyle: "medium", timeStyle: "short" }) : null;
  return (
    <Panel title={t("workers")} note={t("workersNote")} flush>
      <ul className="divide-y divide-line text-sm">
        {workers.jobs.map((job) => (
          <li
            key={job.worker}
            className="flex flex-wrap items-start justify-between gap-x-4 gap-y-1 px-4 py-2.5"
          >
            <div>
              <p className="font-medium">{t(`worker_${job.worker}`)}</p>
              <p className="text-xs text-muted">
                {job.last_success
                  ? t("lastSuccess", { time: time(job.last_success) ?? "" })
                  : t("noSuccess")}
                {job.failures > 0 && ` · ${t("failures", { count: job.failures })}`}
              </p>
            </div>
            <Badge tone={jobTones[job.state]}>{t(`job_${job.state}`)}</Badge>
          </li>
        ))}
      </ul>
      <dl className="grid gap-x-6 gap-y-2 border-t border-line px-4 py-3 text-sm sm:grid-cols-2">
        <Figure label={t("queue")}>
          <span className={workers.is_queue_long ? "text-warn" : undefined}>
            {workers.queue === null ? t("queueSilent") : format.number(workers.queue)}
          </span>
        </Figure>
        {workers.usage.map((one) => (
          <Figure
            key={one.source}
            label={t("usage", { source: one.source })}
            note={one.is_waiting && t("paused")}
          >
            {t("usageOf", { used: one.used, allowed: one.allowed })}
          </Figure>
        ))}
        {workers.checks.map(({ check, count }) => (
          <Figure key={check} label={t(`check_${check}`)}>
            <span className={count > 0 ? "font-medium text-danger" : undefined}>
              {format.number(count)}
            </span>
          </Figure>
        ))}
      </dl>
    </Panel>
  );
}
