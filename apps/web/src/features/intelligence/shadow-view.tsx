"use client";

import { useQuery } from "@tanstack/react-query";
import { FlaskConical, SearchX } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { useSearchParams } from "next/navigation";
import { Badge } from "@/components/ui/badge";
import { Empty } from "@/components/ui/empty";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { PageHeader } from "@/components/ui/page-header";
import { Panel } from "@/components/ui/panel";
import { Segmented } from "@/components/ui/segmented";
import { Select } from "@/components/ui/select";
import { Stat, StatStrip } from "@/components/ui/stat";
import { useMoney } from "@/features/cards/describe";
import { currentChoices, replaceAddress } from "@/lib/address";
import { useDay } from "./assessed";
import { Figure, Out, usePercent } from "./printing";
import { shadowReport, type Closed, type Purchase, type ShadowReport } from "./queries";
import {
  after,
  isComparison,
  parseShadow,
  periods,
  strategies,
  toShadowAddress,
  type Performance,
  type ShadowChoices,
  type Strategy,
  type StrategyRecord,
} from "./shadow-choices";

const CURRENCY = "USD";

/** What the strategies chose with money that does not exist, and what became of it. */
export function ShadowView() {
  const t = useTranslations("shadow");
  const intelligence = useTranslations("intelligence");
  const choices = parseShadow(useSearchParams());
  const found = useQuery(shadowReport(choices.budget, choices.strategy));
  const show = (change: Partial<ShadowChoices>) =>
    replaceAddress(toShadowAddress({ ...parseShadow(currentChoices()), ...change }), {
      toTop: false,
    });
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
      {data && data.rounds === 0 && (
        <Empty
          icon={data.is_on ? FlaskConical : SearchX}
          title={data.is_on ? t("soon") : intelligence("off")}
        >
          {data.is_on && t("soonNote")}
        </Empty>
      )}
      {data && data.rounds > 0 && (
        <div className="grid gap-4">
          <Rounds report={data} />
          <Laboratory report={data} choices={choices} onChange={show} />
          <Purchases report={data} choices={choices} onChange={show} />
          <Panel title={t("how")}>
            <div className="grid gap-2 text-sm text-pretty text-muted">
              {(["howRound", "howPrice", "howNet", "howLost", "howFixed", "howGates"] as const).map(
                (part) => (
                  <p key={part}>{t(part)}</p>
                ),
              )}
            </div>
          </Panel>
        </div>
      )}
    </>
  );
}

function Rounds({ report }: { report: ShadowReport }) {
  const t = useTranslations("shadow");
  const intelligence = useTranslations("intelligence");
  const format = useFormatter();
  const day = useDay();
  const closed = Object.entries(report.closed) as [Closed["gate"], number][];
  return (
    <section aria-label={t("rounds")} className="grid gap-2">
      <StatStrip className="sm:grid-cols-3">
        <Stat
          label={t("rounds")}
          value={format.number(report.rounds)}
          note={report.started_on && t("since", { day: day(report.started_on) })}
        />
        <Stat
          label={t("next")}
          value={report.next_on ? day(report.next_on) : "–"}
          note={t("nextNote")}
        />
        <Stat
          label={t("considered")}
          value={format.number(report.considered)}
          note={
            closed.length > 0 &&
            t("closed", {
              gates: format.list(
                closed.map(
                  ([gate, count]) => `${intelligence(`gate_${gate}`)} ${format.number(count)}`,
                ),
                { type: "unit" },
              ),
            })
          }
        />
      </StatStrip>
      <p className="text-xs text-pretty text-muted">{t("notReal")}</p>
    </section>
  );
}

function Laboratory({
  report,
  choices,
  onChange,
}: {
  report: ShadowReport;
  choices: ShadowChoices;
  onChange: (change: Partial<ShadowChoices>) => void;
}) {
  const t = useTranslations("shadow");
  const money = useMoney();
  const day = useDay();
  const horizon = report.horizons.find(({ days }) => days === choices.days);
  const order = (record: StrategyRecord) => strategies.indexOf(record.strategy);
  const records = report.records.toSorted((a, b) => order(a) - order(b));
  return (
    <Panel
      title={t("laboratory")}
      note={t("laboratoryNote")}
      flush
      actions={
        <>
          <Select
            label={t("budget")}
            value={String(report.budget)}
            onChange={(event) => onChange({ budget: Number(event.target.value) })}
          >
            {report.budgets.map((budget) => (
              <option key={budget} value={budget}>
                {money(String(budget), CURRENCY)}
              </option>
            ))}
          </Select>
          <Segmented
            label={t("period")}
            value={choices.days}
            options={periods.map((days) => ({ value: days, label: t("days", { days }) }))}
            onChange={(days) => onChange({ days })}
          />
        </>
      }
    >
      <p className="px-4 pb-3 text-sm text-pretty text-muted" role="status">
        {horizon?.rounds
          ? t("lookedAt", { count: horizon.rounds })
          : horizon?.first_on
            ? t("firstOn", { day: day(horizon.first_on), days: choices.days })
            : t("noLook")}
        {horizon && horizon.missed > 0 && ` ${t("missedLooks", { count: horizon.missed })}`}
      </p>
      <ul className="@container divide-y divide-line border-t border-line">
        {records.map((record) => (
          <li
            key={`${record.strategy}-${record.version}-${record.is_replay}`}
            className="grid gap-x-6 gap-y-3 px-4 py-3 @min-[54rem]:grid-cols-[17rem_minmax(0,1fr)]"
          >
            <About record={record} />
            <Numbers record={record} days={choices.days} />
          </li>
        ))}
      </ul>
    </Panel>
  );
}

function About({ record }: { record: StrategyRecord }) {
  const t = useTranslations("shadow");
  const intelligence = useTranslations("intelligence");
  const { strategy, version } = record;
  return (
    <div className="min-w-0">
      <h3 className="font-medium">{t(`strategy_${strategy}`)}</h3>
      <p className="text-xs text-pretty text-muted">{t(`about_${strategy}`)}</p>
      <p className="mt-1 flex flex-wrap gap-1">
        <Badge>{intelligence("version", { version })}</Badge>
        {isComparison(strategy) && <Badge tone="accent">{t("comparison")}</Badge>}
        {record.is_replay && <Badge tone="warn">{t("replay")}</Badge>}
        {!record.is_in_use && <Badge>{t("old")}</Badge>}
      </p>
    </div>
  );
}

function Numbers({ record, days }: { record: StrategyRecord; days: number }) {
  const t = useTranslations("shadow");
  const format = useFormatter();
  const percent = usePercent();
  const found = after(record, days);
  const isEmpty = record.cards === 0 && !isComparison(record.strategy);
  return (
    <div className="grid content-start gap-2">
      {isEmpty && <p className="text-sm text-muted">{t("kept")}</p>}
      {record.is_graded && days < 180 && <p className="text-sm text-muted">{t("away")}</p>}
      <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm @min-[34rem]:grid-cols-4">
        {found && <Outcome found={found} drawdown={record.drawdown} />}
        {!isComparison(record.strategy) && !isEmpty && (
          <>
            <Figure label={t("cards")} note={t("cardsNote", { count: record.rounds })}>
              {format.number(record.cards)}
            </Figure>
            <Figure label={t("sold")} note={t("soldNote")}>
              {record.sold === null ? t("unknown") : format.number(record.sold)}
            </Figure>
            {record.alike !== null && (
              <Figure label={t("alike")} note={t("alikeNote")}>
                <bdi>{percent(record.alike)}</bdi>
              </Figure>
            )}
            {record.holds !== null && (
              <Figure label={t("holds")} note={t("holdsNote")}>
                {t("days", { days: record.holds })}
              </Figure>
            )}
          </>
        )}
      </dl>
      {found && !found.is_enough && (
        <p className="text-xs text-pretty text-muted">{t("tooFew", { count: found.periods })}</p>
      )}
    </div>
  );
}

function Outcome({ found, drawdown }: { found: Performance; drawdown: string | null }) {
  const t = useTranslations("shadow");
  const percent = usePercent();
  return (
    <>
      <Figure
        label={t("net")}
        note={
          found.portfolios === 1
            ? t("rangeOne")
            : t("range", {
                lowest: percent(found.lowest, true),
                highest: percent(found.highest, true),
              })
        }
      >
        <bdi className="font-semibold">{percent(found.net, true)}</bdi>
      </Figure>
      <Figure label={t("marked")} note={t("markedNote")}>
        <bdi>{percent(found.marked, true)}</bdi>
      </Figure>
      {found.ahead !== null && (
        <Figure label={t("ahead")} note={t("aheadNote")}>
          <bdi>{percent(found.ahead, true)}</bdi>
        </Figure>
      )}
      <Figure label={t("positive")} note={t("positiveNote", { count: found.portfolios })}>
        <bdi>{percent(found.positive)}</bdi>
      </Figure>
      {found.lost !== null && (
        <Figure label={t("lost")} note={t("lostNote", { count: found.bought })}>
          <bdi>{percent(found.lost)}</bdi>
        </Figure>
      )}
      <Figure
        label={t("used")}
        note={found.fees !== null && t("fees", { part: percent(found.fees) })}
      >
        <bdi>{percent(found.used)}</bdi>
      </Figure>
      {drawdown !== null && (
        <Figure label={t("drawdown")} note={t("drawdownNote")}>
          <bdi>{percent(drawdown)}</bdi>
        </Figure>
      )}
      {found.missed + found.unpriced > 0 && (
        <Figure label={t("missed")} note={t("unpriced", { count: found.unpriced })}>
          {found.missed}
        </Figure>
      )}
    </>
  );
}

function Purchases({
  report,
  choices,
  onChange,
}: {
  report: ShadowReport;
  choices: ShadowChoices;
  onChange: (change: Partial<ShadowChoices>) => void;
}) {
  const t = useTranslations("shadow");
  const day = useDay();
  const { purchases, bought_on } = report;
  return (
    <Panel
      title={t("purchases")}
      note={bought_on ? t("purchasesNote", { day: day(bought_on) }) : undefined}
      flush
      actions={
        <Select
          label={t("strategy")}
          value={choices.strategy}
          onChange={(event) => onChange({ strategy: event.target.value as Strategy })}
        >
          {strategies
            .filter((strategy) => strategy !== "benchmark" && strategy !== "cash")
            .map((strategy) => (
              <option key={strategy} value={strategy}>
                {t(`strategy_${strategy}`)}
              </option>
            ))}
        </Select>
      }
    >
      {purchases.length === 0 ? (
        <p className="px-4 pb-4 text-sm text-pretty text-muted">
          {bought_on ? t("kept") : t("purchasesLater", { days: report.shown_after })}
        </p>
      ) : (
        <ul className="@container divide-y divide-line border-t border-line">
          {purchases.map((purchase) => (
            <Bought key={purchase.id} purchase={purchase} />
          ))}
        </ul>
      )}
    </Panel>
  );
}

const tones = { bought: "good", gone: "warn", dearer: "warn", no_money: "warn" } as const;

function Bought({ purchase }: { purchase: Purchase }) {
  const t = useTranslations("shadow");
  const intelligence = useTranslations("intelligence");
  const format = useFormatter();
  const money = useMoney();
  const percent = usePercent();
  const { outcome, paid, sold, heat, score, margin, grading_rate } = purchase;
  const details = [
    purchase.set_name,
    purchase.rarity,
    purchase.finish !== "Normal" && purchase.finish,
  ];
  return (
    <li className="grid gap-x-6 gap-y-2 px-4 py-3 @min-[54rem]:grid-cols-[17rem_minmax(0,1fr)_auto]">
      <div className="min-w-0">
        <p className="font-medium wrap-anywhere">
          <bdi>{purchase.name}</bdi>{" "}
          <bdi className="text-sm font-normal text-muted">{purchase.number}</bdi>
        </p>
        <p className="text-xs text-muted">
          <bdi>{details.filter(Boolean).join(" · ")}</bdi>
        </p>
        <p className="mt-1 flex flex-wrap gap-1">
          <Badge tone={tones[outcome]}>{t(`outcome_${outcome}`)}</Badge>
          <Badge>{intelligence(`confidence_${purchase.confidence}`)}</Badge>
        </p>
      </div>
      <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm @min-[34rem]:grid-cols-4">
        <Figure label={t("price")} note={t("low", { low: money(purchase.low, CURRENCY) ?? "" })}>
          <bdi>{money(purchase.pay, CURRENCY)}</bdi>
        </Figure>
        <Figure label={t("cost")} note={t("costNote")}>
          <bdi>{money(purchase.cost, CURRENCY)}</bdi>
        </Figure>
        <Figure label={t("nextDay")} note={t(`outcomeNote_${outcome}`)}>
          <bdi>{paid === null ? "–" : money(paid, CURRENCY)}</bdi>
        </Figure>
        <Figure
          label={t("why")}
          note={sold === null ? t("soldUnknown") : t("soldTimes", { count: sold })}
        >
          <ul>
            {heat !== null && <li>{t("whyHeat", { place: format.number(Math.floor(heat)) })}</li>}
            {score !== null && (
              <li>{t("whyScore", { score: format.number(Math.floor(score)) })}</li>
            )}
            {margin !== null && <li>{t("whyMargin", { part: percent(margin, true) })}</li>}
            {grading_rate !== null && (
              <li>{t("whyGrading", { part: percent(grading_rate, true) })}</li>
            )}
          </ul>
        </Figure>
      </dl>
      {purchase.url && <Out href={purchase.url}>{t("source")}</Out>}
    </li>
  );
}
