"use client";

import { useQuery } from "@tanstack/react-query";
import { useFormatter, useNow, useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { lines } from "@/components/chart/points";
import { TimeChart } from "@/components/chart/time-chart";
import { Badge } from "@/components/ui/badge";
import { Delta } from "@/components/ui/delta";
import { Meter } from "@/components/ui/meter";
import { LoadError, Skeleton } from "@/components/ui/notice";
import { PageHeader } from "@/components/ui/page-header";
import { Panel } from "@/components/ui/panel";
import { useMoney } from "@/features/cards/describe";
import { soldSearchUrl } from "@/features/cards/ebay";
import { WatchButton } from "@/features/watchlist/watch-button";
import { priceSources } from "@/lib/price-sources";
import { DealFigures, GradingFigures, StatusBadge, useDay } from "./assessed";
import { useMarketName } from "./heat";
import { Models } from "./market-view";
import { Figure, Out, PrintingName, usePercent } from "./printing";
import { cardEvidence, type Evidence, type GradingRange, type Sale } from "./queries";
import { scoresOf } from "./standing";

const parts = ["offers", "breadth", "character", "comparables"] as const;

/** Everything that the conclusions about one card rest on, so that anyone can check them. */
export function EvidenceView({ id }: { id: string }) {
  const t = useTranslations("intelligence");
  const found = useQuery(cardEvidence(id));
  const { data } = found;
  return (
    <>
      <PageHeader
        title={data?.card.printing.name ?? t("evidence")}
        intro={t("evidenceIntro")}
        crumbs={[{ href: "/market-intelligence", label: t("title") }]}
      />
      {found.isPending && <Skeleton className="h-96" />}
      {found.isError && <LoadError error={found.error} />}
      {data && (
        <div className="grid items-start gap-4 lg:grid-cols-2">
          <div className="grid gap-4">
            <Standing found={data} />
            <Prices found={data} />
            <Rank found={data} />
            <Panel title={t("how")} note={t("howNote")}>
              <Models models={data.models} />
            </Panel>
          </div>
          <div className="grid gap-4">
            <Value found={data} />
            <Deal found={data} />
            {data.card.grading && <Grading grading={data.card.grading} currency={data.currency} />}
            <Sales
              title={t("salesUsed")}
              note={t("salesUsedNote")}
              none={t("salesNone")}
              sales={data.sales}
              currency={data.currency}
            />
            <Sales
              title={t("salesHeld")}
              note={t("salesHeldNote")}
              none={t("noMovers")}
              sales={data.held_back}
              currency={data.currency}
            />
          </div>
        </div>
      )}
    </>
  );
}

type Shown = { found: Evidence };

function Standing({ found: { card, currency } }: Shown) {
  const t = useTranslations("intelligence");
  const market = useMarketName();
  const { printing, closed } = card;
  return (
    <Panel title={t("standing")} note={market(printing)}>
      <div className="grid gap-3 text-sm">
        <PrintingName printing={printing}>
          <p className="mt-1 flex flex-wrap gap-1">
            <StatusBadge status={card.status} />
            <Badge>{t(`confidence_${card.confidence}`)}</Badge>
          </p>
        </PrintingName>
        <ul className="grid gap-1">
          {(["identity", "price", "fresh", "confidence", "risk"] as const).map((gate) => {
            const stop = closed.find((one) => one.gate === gate);
            return (
              <li key={gate} className="grid grid-cols-[9rem_1fr] gap-3">
                <span>{t(`gate_${gate}`)}</span>
                <span className={stop ? "text-warn" : "text-good"}>
                  {stop ? t(`reason_${stop.reason}`) : t("gateOpen")}
                </span>
              </li>
            );
          })}
        </ul>
        {card.warnings.length > 0 && (
          <ul className="grid list-disc gap-1 ps-5 text-muted">
            {card.warnings.map((warning) => (
              <li key={warning}>{t(`reason_${warning}`)}</li>
            ))}
          </ul>
        )}
        <dl className="grid grid-cols-2 gap-x-4 gap-y-2 sm:grid-cols-3">
          {scoresOf(card).map((score) => (
            <Figure key={score} label={t(`score_${score}`)}>
              {t(`level_${card.scores[score] ?? "unknown"}`)}
            </Figure>
          ))}
        </dl>
        <p className="text-xs text-muted">{t("scoresNote")}</p>
        <p className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <Out href={printing.url}>TCGplayer</Out>
          <Out href={soldSearchUrl({ ...printing, kind: "card" }, null)}>{t("soldSearch")}</Out>
          <WatchButton
            card={printing}
            prices={{ raw: { amount: card.price, sales: null, is_sure: false }, "10": null }}
            currency={currency}
          />
        </p>
      </div>
    </Panel>
  );
}

function Value({ found: { card, currency } }: Shown) {
  const t = useTranslations("intelligence");
  const money = useMoney();
  const day = useDay();
  const { value } = card;
  return (
    <Panel title={t("value")} note={t("valueNote")}>
      {value ? (
        <dl className="grid grid-cols-2 gap-x-4 gap-y-3 text-sm">
          <Figure label={t("valueMiddle")} note={t(`basis_${value.basis}`, { count: value.sales })}>
            <bdi className="text-2xl font-semibold">{money(value.amount, currency, true)}</bdi>
          </Figure>
          <Figure label={t("valueRange")} note={t(`confidence_${value.confidence}`)}>
            <bdi>{money(value.low, currency, true)}</bdi> –{" "}
            <bdi>{money(value.high, currency, true)}</bdi>
          </Figure>
          <Figure label={t("since")}>{day(value.since)}</Figure>
          <Figure label={t("lastSold")}>
            {value.last_sold_on ? day(value.last_sold_on) : t("notKnown")}
          </Figure>
        </dl>
      ) : (
        <p className="text-sm">
          <strong>{t("noValue")}</strong> {card.refusal && t(`reason_${card.refusal}`)}
        </p>
      )}
      <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-3 border-t border-line pt-3 text-sm">
        <Figure label={t("marketPrice")} note={t("marketPriceNote")}>
          <bdi>{money(card.price, currency)}</bdi>
        </Figure>
        <Figure label={t("offer")} note={t("offerNote")}>
          {card.asked === null ? t("notKnown") : <bdi>{money(card.asked, currency)}</bdi>}
        </Figure>
        <Figure label={t("queriedOn")}>
          {card.queried_on ? day(card.queried_on) : t("notKnown")}
        </Figure>
        <Figure label={t("changedOn")}>
          {card.source_changed_on ? day(card.source_changed_on) : t("notKnown")}
        </Figure>
      </dl>
    </Panel>
  );
}

function Deal({ found: { card, currency, is_paused } }: Shown) {
  const t = useTranslations("intelligence");
  return (
    <Panel title={t("undervalued")} note={t("undervaluedNote")}>
      {card.deal ? (
        <dl className="grid grid-cols-2 gap-x-4 gap-y-3 text-sm">
          <DealFigures card={card} currency={currency} />
        </dl>
      ) : (
        <p className="text-sm text-muted">{t(is_paused ? "paused" : "dealNone")}</p>
      )}
    </Panel>
  );
}

function Grading({ grading, currency }: { grading: GradingRange; currency: string }) {
  const t = useTranslations("intelligence");
  const money = useMoney();
  return (
    <Panel
      title={t("grading")}
      note={t("gradingNote")}
      actions={<StatusBadge status={grading.status} />}
    >
      <dl className="grid grid-cols-2 gap-x-4 gap-y-3 text-sm">
        <GradingFigures grading={grading} currency={currency} />
        <Figure label={t("worst")} note={t("worstNote")}>
          <Delta amount={Number(grading.careful.worst)} currency={currency} isUnsure isEstimate />
        </Figure>
        <Figure label="PSA 10" note={t("sales", { count: grading.sales })}>
          <bdi>{money(grading.careful.ten, currency, true)}</bdi> –{" "}
          <bdi>{money(grading.hopeful.ten, currency, true)}</bdi>
        </Figure>
      </dl>
      <h3 className="mt-3 mb-1 text-sm font-medium">{t("sensitivity")}</h3>
      <ul className="grid gap-1 text-sm">
        {grading.sensitivity.map(({ change, average }) => (
          <li key={change} className="flex justify-between gap-4">
            <span>{t(`change_${change}`)}</span>
            <Delta amount={Number(average)} currency={currency} isUnsure isEstimate />
          </li>
        ))}
      </ul>
      <p className="mt-2 text-xs text-pretty text-muted">
        {t(grading.is_own ? "chanceOwn" : "chanceCompany")}
      </p>
      <Out href={grading.url}>{t("gradedSales")}</Out>
    </Panel>
  );
}

function Rank({ found: { rank, heat } }: Shown) {
  const t = useTranslations("intelligence");
  const day = useDay();
  const percent = usePercent();
  return (
    <Panel title={t("signals")} note={t("signalsNote")}>
      {heat && (
        <p className="mb-3 flex flex-wrap gap-x-4 text-sm">
          {(["day", "week", "month"] as const).map(
            (span) =>
              heat[span] !== null && (
                <span key={span} className="inline-flex items-center gap-1">
                  <Delta fraction={Number(heat[span])} digits={1} /> {t(`in_${span}`)}
                </span>
              ),
          )}
          {heat.place !== null && (
            <span>{t("place", { share: percent(Number(heat.place) / 100) })}</span>
          )}
        </p>
      )}
      {rank ? (
        <ul className="grid gap-2 text-sm">
          {parts.map((part) => (
            <li key={part} className="grid grid-cols-[1fr_5rem_2.5rem] items-center gap-3">
              <span>{t(`part_${part}`)}</span>
              <Meter share={rank.unknown.includes(part) ? 0 : (rank.parts[part] ?? 0) / 100} />
              <span className="text-end text-muted tabular-nums">
                {rank.unknown.includes(part) ? "?" : Math.round(rank.parts[part] ?? 0)}
              </span>
            </li>
          ))}
          <li className="text-xs text-muted">
            {t("rankedOn", {
              score: Math.floor(Number(rank.score)),
              date: day(rank.ranked_on),
              version: rank.method,
            })}
          </li>
        </ul>
      ) : (
        <p className="text-sm text-muted">{t("notRanked")}</p>
      )}
    </Panel>
  );
}

function Prices({ found: { card, currency, history } }: Shown) {
  const t = useTranslations("intelligence");
  const format = useFormatter();
  const end = useNow().getTime();
  const points = lines(
    history.map(({ at, value }) => ({ observed_at: at, amount: value, currency })),
    end,
  );
  const text = (amount: number) => format.number(amount, { style: "currency", currency });
  return (
    <Panel title={t("history")} note={t("marketPriceNote")}>
      {history.length < 2 ? (
        <p className="text-sm text-muted">{t("noHistory")}</p>
      ) : (
        <TimeChart
          series={[{ name: "RAW", tone: "raw", look: "steps", parts: points }]}
          start={points[0]?.[0]?.at ?? end}
          end={end}
          label={t("historyOf", { name: card.printing.name })}
          text={text}
          axisText={(amount) =>
            format.number(amount, { style: "currency", currency, maximumFractionDigits: 0 })
          }
          className="h-44"
        />
      )}
    </Panel>
  );
}

function Sales({
  title,
  note,
  none,
  sales,
  currency,
}: {
  title: string;
  note: string;
  none: ReactNode;
  sales: Sale[];
  currency: string;
}) {
  const t = useTranslations("intelligence");
  const condition = useTranslations("conditions");
  const money = useMoney();
  const day = useDay();
  return (
    <Panel title={title} note={note} flush>
      {sales.length === 0 ? (
        <p className="px-4 pb-4 text-sm text-muted">{none}</p>
      ) : (
        <ul
          aria-label={title}
          tabIndex={0}
          className="max-h-96 divide-y divide-line overflow-y-auto border-t border-line text-sm"
        >
          {sales.map((sale, index) => (
            <li key={index} className="grid gap-0.5 px-4 py-2">
              <p className="flex justify-between gap-4">
                <span>{day(sale.sold_on)}</span>
                <bdi className="font-medium">{money(sale.price, currency)}</bdi>
              </p>
              <p className="text-xs wrap-anywhere text-muted">
                <bdi>{sale.title}</bdi>
              </p>
              <p className="flex flex-wrap gap-x-3 text-xs text-muted">
                <span>
                  {sale.condition && sale.condition !== "not_understood"
                    ? condition(sale.condition)
                    : t("noCondition")}
                </span>
                {sale.in_value && <span className="text-good">{t("inValue")}</span>}
                {sale.held_back && (
                  <span className="text-warn">{t(`held_${sale.held_back as "worn"}`)}</span>
                )}
                {sale.url && (
                  <a
                    href={sale.url}
                    target="_blank"
                    rel="noreferrer"
                    className="text-action hover:underline"
                  >
                    {sale.marketplace}
                  </a>
                )}
                <SourceName provider={sale.provider} />
              </p>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

function SourceName({ provider }: { provider: string }) {
  const t = useTranslations("intelligence");
  const source = priceSources[provider];
  return source ? (
    <a href={source.url} target="_blank" rel="noreferrer" className="text-action hover:underline">
      {t("pricesBy", { source: source.name })}
    </a>
  ) : (
    <span>{provider}</span>
  );
}
