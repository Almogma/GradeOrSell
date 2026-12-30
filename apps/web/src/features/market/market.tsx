"use client";

import { useQuery } from "@tanstack/react-query";
import { ExternalLink } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { useState, type ReactNode } from "react";
import { lines, type Series } from "@/components/chart/points";
import {
  Legend,
  NoChart,
  TimeChart,
  type ChartEvent,
  type ChartLevel,
} from "@/components/chart/time-chart";
import { Delta } from "@/components/ui/delta";
import { LoadError, Skeleton } from "@/components/ui/notice";
import { Segmented } from "@/components/ui/segmented";
import { useMoney } from "@/features/cards/describe";
import { soldSearchUrl, type SoldGrade } from "@/features/cards/ebay";
import { cardPrice, cardSales, cardTarget } from "@/features/cards/queries";
import { cardPopulation, cardWorth, collectedSales } from "@/features/graded-sales/queries";
import { Attribution } from "@/features/graded-sales/sources";
import type { Card, CollectedSales } from "@/lib/api/client";
import { cn } from "@/lib/cn";
import { GradeRail } from "./grade-rail";
import {
  changeOf,
  gradedSeries,
  gradePlates,
  inPeriod,
  periodNames,
  populationSeries,
  pricesFromSales,
  type Period,
} from "./series";
import { MarketFacts } from "./market-facts";

const views = ["raw", "graded", "pop"] as const;
type View = (typeof views)[number];

const ten: SoldGrade = { company: "PSA", grade: "10" };
const nine: SoldGrade = { company: "PSA", grade: "9" };

/** The market of one printing: its raw price, its graded sales and how many were graded. */
export function Market({ item }: { item: Card }) {
  const t = useTranslations("market");
  const isSealed = item.card.kind === "sealed";
  const isGraded = item.copy_info.grading_company !== null;
  const [view, setView] = useState<View>(isGraded ? "graded" : "raw");
  return (
    <section aria-labelledby="market-title" className="min-w-0 panel">
      <div className="flex min-h-12 flex-wrap items-center gap-x-4 gap-y-2 border-b border-line px-4 py-2">
        <h2 id="market-title" className="text-lg font-semibold">
          {t("title")}
        </h2>
        {!isSealed && (
          <Segmented
            label={t("show")}
            value={view}
            onChange={setView}
            options={views.map((name) => ({ value: name, label: t(`view_${name}`) }))}
          />
        )}
      </div>
      <div className={cn("grid", !isSealed && "xl:grid-cols-[minmax(0,1fr)_17rem]")}>
        <div className="min-w-0 p-4">
          {view === "raw" ? <Raw item={item} /> : <Graded item={item} view={view} />}
        </div>
        {!isSealed && (
          <MarketFacts item={item} className="border-line p-4 max-xl:border-t xl:border-s" />
        )}
      </div>
    </section>
  );
}

function Raw({ item }: { item: Card }) {
  const t = useTranslations("market");
  const money = useMoney();
  const price = useQuery(cardPrice(item.id));
  const target = useQuery(cardTarget(item.id));
  const currency = price.data?.product?.currency ?? "USD";
  const [now] = useState(() => Date.now());
  if (price.isPending) return <Skeleton className="h-80" />;
  if (price.isError) return <LoadError error={price.error} />;
  const { product, history, source } = price.data;
  // Without a product the history would be of another one.
  const parts = product ? lines(history, now) : [];
  const { price: paid, currency: paidIn, acquired_on: acquired } = item.copy_info;
  const levels: ChartLevel[] = [];
  if (paid && paidIn === currency) levels.push({ amount: Number(paid), label: t("paid") });
  if (target.data && target.data.currency === currency && !target.data.reached_at) {
    levels.push({ amount: Number(target.data.amount), label: t("target") });
  }
  return (
    <Timeline
      series={parts.length > 0 ? [{ name: "RAW", tone: "raw", look: "steps", parts }] : []}
      now={now}
      start="3M"
      text={(amount) => money(String(amount), currency) ?? ""}
      currency={currency}
      label={(range) => t("rawLabel", range)}
      empty={t("noRaw")}
      hasHeadline
      levels={levels}
      events={acquired ? [{ at: Date.parse(acquired), label: t("bought") }] : []}
      note={product && source ? t("rawNote", { source }) : undefined}
      links={
        <SoldLinks
          card={item.card}
          grades={[{ name: item.card.kind === "sealed" ? "" : "RAW", grade: null }]}
        />
      }
    />
  );
}

/** Sales that are not there yet are not the same as no sales. */
function whyNoSales(collected: CollectedSales | null | undefined) {
  if (collected?.status === "review") return "noGraded_choose";
  return collected?.entry && !collected.checked_at ? "noGraded_waiting" : "noGraded";
}

function Graded({ item, view }: { item: Card; view: "graded" | "pop" }) {
  const t = useTranslations("market");
  const format = useFormatter();
  const money = useMoney();
  const [now] = useState(() => Date.now());
  const isRaw = item.copy_info.grading_company === null && !item.sold_on;
  const sales = useQuery(cardSales(item.id));
  const population = useQuery(cardPopulation(item.id));
  const worth = useQuery({ ...cardWorth(item.id), enabled: isRaw });
  const collected = useQuery(collectedSales(item.id)).data?.result;
  const error = sales.error ?? population.error ?? worth.error;
  if (error) return <LoadError error={error} />;
  if (!sales.data || !population.data || (isRaw && !worth.data)) {
    return <Skeleton className="h-80" />;
  }
  const { series, currency } = gradedSeries(sales.data);
  const compared = worth.data?.price;
  const prices = compared
    ? new Map(
        compared.prices.flatMap(({ grade, value }) =>
          value ? [[grade, { amount: value, currency: compared.currency }] as const] : [],
        ),
      )
    : pricesFromSales(sales.data.summaries, currency);
  const day = (value: string) =>
    format.dateTime(new Date(value), { dateStyle: "medium", timeZone: "UTC" });
  const { days, grades } = population.data;
  const last = days.at(-1);
  const isShortHistory = days.length === 1;
  const links = (
    <SoldLinks
      card={item.card}
      grades={[
        { name: "PSA 10", grade: ten },
        { name: "PSA 9", grade: nine },
      ]}
    />
  );
  return (
    <>
      {view === "graded" ? (
        <Timeline
          key="graded"
          series={series}
          now={now}
          start="12M"
          text={(amount) => money(String(amount), currency) ?? ""}
          currency={currency}
          label={(range) => t("gradedLabel", range)}
          empty={t(whyNoSales(collected))}
          note={series.length > 0 ? t("gradedNote") : undefined}
          links={links}
        />
      ) : (
        <Timeline
          key="pop"
          // One reading is no history. The numbers are in the table below.
          series={isShortHistory ? [] : populationSeries(population.data)}
          now={now}
          start="MAX"
          text={(amount) => format.number(amount)}
          label={(range) => t("popLabel", range)}
          empty={days[0] ? t("popStarts", { date: day(days[0].day) }) : t("noPop")}
          note={!isShortHistory && days[0] ? t("popSince", { date: day(days[0].day) }) : undefined}
          links={links}
        />
      )}
      <div className="mt-4 border-t border-line pt-4">
        <GradeRail plates={gradePlates(grades, prices)} />
        <p className="mt-2 text-xs text-muted">
          {t("onlyTop")} {last && t("popSource", { date: day(last.day) })}
        </p>
        {compared && <Attribution keys={compared.prices.map(({ source }) => source)} />}
      </div>
    </>
  );
}

/** A chart with the choice of its period. */
function Timeline({
  series,
  now,
  start,
  text,
  currency,
  label,
  empty,
  hasHeadline = false,
  events,
  levels,
  note,
  links,
}: {
  series: Series[];
  now: number;
  /** The period to begin with. */
  start: Period;
  text: (amount: number) => string;
  /** Of the amounts, when they are money. */
  currency?: string | undefined;
  label: (range: { low: string; high: string }) => string;
  empty: string;
  /** The last value and its change, in large letters. */
  hasHeadline?: boolean;
  events?: ChartEvent[];
  levels?: ChartLevel[];
  note: string | undefined;
  links: ReactNode;
}) {
  const t = useTranslations("market");
  const format = useFormatter();
  const [period, setPeriod] = useState(start);
  const shown = inPeriod(series, period, now);
  const amounts = shown.series.flatMap(({ parts }) => parts.flat().map(({ amount }) => amount));
  const [lead] = shown.series;
  const [low, high] = [Math.min(...amounts), Math.max(...amounts)];
  const axisText = (amount: number) =>
    currency
      ? format.number(amount, {
          style: "currency",
          currency,
          maximumFractionDigits: high < 10 ? 2 : 0,
        })
      : format.number(amount, { maximumFractionDigits: 0 });
  return (
    <>
      <div className="mb-3 flex min-h-9 flex-wrap items-center justify-between gap-x-4 gap-y-2">
        {hasHeadline && lead ? (
          <Headline series={lead} text={text} currency={currency} />
        ) : (
          <Legend series={series} />
        )}
        {series.length > 0 && (
          <div dir="ltr">
            <Segmented
              label={t("period")}
              value={period}
              onChange={setPeriod}
              options={periodNames.map((name) => ({
                value: name,
                label: name,
                title: `${name}: ${t(`period_${name}`)}`,
              }))}
            />
          </div>
        )}
      </div>
      {series.length === 0 ? (
        <NoChart>{empty}</NoChart>
      ) : amounts.length === 0 ? (
        <NoChart>{t("nothingThen")}</NoChart>
      ) : (
        <>
          <TimeChart
            series={shown.series}
            start={shown.start}
            end={now}
            text={text}
            axisText={axisText}
            label={label({ low: text(low), high: text(high) })}
            className="h-64"
            {...(events && { events })}
            {...(levels && { levels })}
          />
          <p className="mt-1 text-xs text-muted">
            {low === high
              ? t("flat", { amount: text(low) })
              : t("range", { low: text(low), high: text(high) })}
            {note && ` · ${note}`}
          </p>
        </>
      )}
      <div className="mt-3">{links}</div>
    </>
  );
}

function Headline({
  series,
  text,
  currency,
}: {
  series: Series;
  text: (amount: number) => string;
  currency: string | undefined;
}) {
  const t = useTranslations("market");
  const last = series.parts.flat().at(-1);
  const change = changeOf(series);
  if (!last) return null;
  return (
    <p className="flex flex-wrap items-baseline gap-x-3">
      <bdi className="text-4xl font-semibold tracking-tight">{text(last.amount)}</bdi>
      {change && change.amount !== 0 && currency && (
        <span>
          <span className="sr-only">{t("change")}: </span>
          <Delta amount={change.amount} fraction={change.rate} currency={currency} />
        </span>
      )}
    </p>
  );
}

/** eBay's own page with the sold items. The user reads it there, and nothing is collected. */
function SoldLinks({
  card,
  grades,
}: {
  card: Card["card"];
  grades: { name: string; grade: SoldGrade }[];
}) {
  const t = useTranslations("market");
  return (
    <p className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
      {grades.map(({ name, grade }) => (
        <a
          key={name}
          href={soldSearchUrl(card, grade)}
          target="_blank"
          rel="noreferrer"
          className="inline-flex items-center gap-1.5 rounded-sm font-medium text-action hover:underline pointer-coarse:min-h-control"
        >
          {t.rich("sold", { name: () => <bdi>{name}</bdi> })}
          <ExternalLink size={14} aria-hidden="true" />
        </a>
      ))}
    </p>
  );
}
