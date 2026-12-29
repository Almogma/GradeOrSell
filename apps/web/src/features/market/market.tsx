"use client";

import { useQuery } from "@tanstack/react-query";
import { ArrowDownRight, ArrowUpRight, ExternalLink } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { useState, type ReactNode } from "react";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { useMoney } from "@/features/cards/describe";
import { soldSearchUrl, type SoldGrade } from "@/features/cards/ebay";
import { lines } from "@/features/cards/price-history";
import { cardPrice, cardSales } from "@/features/cards/queries";
import { usePercent } from "@/features/graded-sales/comparison";
import { useSignedMoney } from "@/features/grading/result";
import { cardPopulation, cardWorth } from "@/features/graded-sales/queries";
import { Attribution } from "@/features/graded-sales/sources";
import type { Card } from "@/lib/api/client";
import { cn } from "@/lib/cn";
import { Legend, MarketChart } from "./chart";
import { GemRate, GradeRail } from "./grade-rail";
import {
  changeOf,
  gemRate,
  gradedSeries,
  gradePlates,
  inPeriod,
  periodNames,
  populationSeries,
  pricesFromSales,
  type Period,
  type Series,
} from "./series";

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
    <section
      aria-labelledby="market-title"
      className="vault grid min-w-0 grid-cols-[minmax(0,1fr)] gap-5 p-5 sm:p-8"
    >
      <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-4">
        <h2 id="market-title" className="text-3xl font-medium">
          {t("title")}
        </h2>
        {!isSealed && (
          <div
            role="group"
            aria-label={t("show")}
            className="grid w-full grid-cols-3 rounded-full border border-line bg-surface p-1 sm:w-auto"
          >
            {views.map((name) => (
              <button
                key={name}
                type="button"
                aria-pressed={view === name}
                onClick={() => setView(name)}
                className={cn(
                  "min-h-control rounded-full px-4 text-lg tracking-wider transition-colors sm:min-w-28",
                  view === name
                    ? "bg-(--gold) font-semibold text-[#14110e]"
                    : "text-muted hover:text-ink",
                )}
              >
                {t(`view_${name}`)}
              </button>
            ))}
          </div>
        )}
      </div>
      {view === "raw" ? <Raw item={item} /> : <Graded item={item} view={view} />}
    </section>
  );
}

function Raw({ item }: { item: Card }) {
  const t = useTranslations("market");
  const money = useMoney();
  const price = useQuery(cardPrice(item.id));
  const currency = price.data?.product?.currency ?? "USD";
  const signed = useSignedMoney(currency);
  const [now] = useState(() => Date.now());
  if (price.isPending) return <Skeleton className="h-72" />;
  if (price.isError) return <ErrorNotice error={price.error} />;
  const { product, history, source } = price.data;
  // Without a product the history would be of another one.
  const parts = product ? lines(history, now) : [];
  const isSealed = item.card.kind === "sealed";
  return (
    <Timeline
      series={parts.length > 0 ? [{ name: "RAW", tone: "gold", look: "steps", parts }] : []}
      now={now}
      start="3M"
      text={(amount) => money(String(amount), currency) ?? ""}
      label={(range) => t("rawLabel", range)}
      empty={t("noRaw")}
      signed={(amount) => signed(String(amount)) ?? ""}
      note={product && source ? t("rawNote", { source }) : undefined}
      links={<SoldLinks card={item.card} grades={[{ name: isSealed ? "" : "RAW", grade: null }]} />}
    />
  );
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
  const error = sales.error ?? population.error ?? worth.error;
  if (error) return <ErrorNotice error={error} />;
  if (!sales.data || !population.data || (isRaw && !worth.data)) {
    return <Skeleton className="h-72" />;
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
  const gems = gemRate(population.data);
  const day = (value: string) =>
    format.dateTime(new Date(value), { dateStyle: "medium", timeZone: "UTC" });
  const { days, grades } = population.data;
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
          label={(range) => t("gradedLabel", range)}
          empty={t("noGraded")}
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
      <div
        className={cn(
          "grid min-w-0 grid-cols-[minmax(0,1fr)] items-center gap-5 border-t border-line pt-5",
          gems && "lg:grid-cols-[minmax(0,1fr)_auto] lg:gap-8",
        )}
      >
        <div className="min-w-0">
          <GradeRail plates={gradePlates(grades, prices)} />
          <p className="mt-2 text-muted">
            {t("onlyTop")} {gems && t("popSource", { date: day(gems.day) })}
          </p>
        </div>
        {gems && <GemRate rate={gems.rate} total={gems.total} />}
      </div>
      {compared && <Attribution keys={compared.prices.map(({ source }) => source)} />}
    </>
  );
}

/** A chart with the choice of its period. */
function Timeline({
  series,
  now,
  start,
  text,
  label,
  empty,
  signed,
  note,
  links,
}: {
  series: Series[];
  now: number;
  /** The period to begin with. */
  start: Period;
  text: (amount: number) => string;
  label: (range: { low: string; high: string }) => string;
  empty: string;
  /** How to write a change. With it, the last value and its change stand in large letters. */
  signed?: (amount: number) => string;
  note: string | undefined;
  links: ReactNode;
}) {
  const t = useTranslations("market");
  const [period, setPeriod] = useState(start);
  const shown = inPeriod(series, period, now);
  const amounts = shown.series.flatMap(({ parts }) => parts.flat().map(({ amount }) => amount));
  const [lead] = shown.series;
  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-4">
        {signed && lead && <Headline series={lead} text={text} signed={signed} />}
        <Legend series={series} />
      </div>
      {series.length === 0 ? (
        <p className="grid min-h-32 place-content-center rounded-xl border border-dashed border-control px-6 py-8 text-center text-lg text-balance text-muted">
          {empty}
        </p>
      ) : (
        <>
          {amounts.length === 0 ? (
            <p className="grid min-h-60 place-content-center text-center text-lg text-muted">
              {t("nothingThen")}
            </p>
          ) : (
            <MarketChart
              {...shown}
              now={now}
              text={text}
              label={label({
                low: text(Math.min(...amounts)),
                high: text(Math.max(...amounts)),
              })}
            />
          )}
          <Periods chosen={period} onChoose={setPeriod} />
        </>
      )}
      <div className="flex flex-wrap items-center justify-between gap-4">
        {series.length > 0 && note && <p className="text-muted">{note}</p>}
        {links}
      </div>
    </>
  );
}

function Headline({
  series,
  text,
  signed,
}: {
  series: Series;
  text: (amount: number) => string;
  signed: (amount: number) => string;
}) {
  const t = useTranslations("market");
  const percent = usePercent({ isSigned: true });
  const last = series.parts.flat().at(-1);
  const change = changeOf(series);
  if (!last) return null;
  const isDown = change !== undefined && change.amount < 0;
  const Arrow = isDown ? ArrowDownRight : ArrowUpRight;
  return (
    <p className="flex flex-wrap items-baseline gap-x-4">
      <bdi className="text-5xl font-semibold">{text(last.amount)}</bdi>
      {change && change.amount !== 0 && (
        <span className={cn("text-xl font-semibold", isDown ? "text-danger" : "text-good")}>
          <span className="sr-only">{t("change")}: </span>
          <Arrow size={20} aria-hidden="true" className="inline" />{" "}
          <bdi>{percent(String(change.rate))}</bdi>
          {" · "}
          <bdi>{signed(change.amount)}</bdi>
        </span>
      )}
    </p>
  );
}

function Periods({ chosen, onChoose }: { chosen: Period; onChoose: (period: Period) => void }) {
  const t = useTranslations("market");
  return (
    <div
      role="group"
      aria-label={t("period")}
      dir="ltr"
      className="flex justify-center gap-1 sm:gap-3"
    >
      {periodNames.map((name) => (
        <button
          key={name}
          type="button"
          aria-pressed={chosen === name}
          aria-label={`${name}: ${t(`period_${name}`)}`}
          onClick={() => onChoose(name)}
          className={cn(
            "min-h-control min-w-14 border-b-2 px-2 text-lg tracking-wide transition-colors",
            chosen === name
              ? "border-(--gold) font-semibold text-(--gold)"
              : "border-transparent text-muted hover:text-ink",
          )}
        >
          {name}
        </button>
      ))}
    </div>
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
    <p className="ms-auto flex flex-wrap items-center gap-2">
      {grades.map(({ name, grade }) => (
        <a
          key={name}
          href={soldSearchUrl(card, grade)}
          target="_blank"
          rel="noreferrer"
          className="inline-flex min-h-control items-center gap-2 rounded-full border border-(--gold) px-4 text-(--gold) transition-colors hover:bg-raised"
        >
          {t.rich("sold", { name: () => <bdi>{name}</bdi> })}
          <ExternalLink size={15} aria-hidden="true" />
        </a>
      ))}
    </p>
  );
}
