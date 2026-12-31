"use client";

import { useQuery } from "@tanstack/react-query";
import { CirclePause, PiggyBank, SearchX } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Delta } from "@/components/ui/delta";
import { Empty } from "@/components/ui/empty";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { PageHeader } from "@/components/ui/page-header";
import { Meter } from "@/components/ui/meter";
import { Panel } from "@/components/ui/panel";
import { Stat, StatStrip } from "@/components/ui/stat";
import { UsualCostsButton } from "@/features/advice/usual-costs-button";
import { useLanguageName, useMoney } from "@/features/cards/describe";
import { currentChoices, replaceAddress } from "@/lib/address";
import { BudgetPicker } from "./budget-picker";
import { parseChoices, toAddress, type Choices } from "./choices";
import { Figure, OpportunityItem, PrintingName, usePercent } from "./opportunity";
import { ReadyTens } from "./ready-tens";
import { marketIntelligence, type Found, type Mover } from "./queries";

const FIRST = 10;
/** What the backtest says about one card or several for the same 500 dollars, with import tax. */
const evidence = [
  { cards: 1, low: -0.46, middle: -0.08, high: 0.71, loss: 0.55 },
  { cards: 2, low: -0.22, middle: 0.13, high: 0.73, loss: 0.35 },
  { cards: 5, low: 0.07, middle: 0.4, high: 0.84, loss: 0.04 },
  { cards: 10, low: 0.16, middle: 0.43, high: 0.8, loss: 0.02 },
] as const;

/** What a budget can buy, by a ranking that is tested on past prices, and how the market stands. */
export function MarketView() {
  const t = useTranslations("intelligence");
  const format = useFormatter();
  const choices = parseChoices(useSearchParams());
  const found = useQuery(marketIntelligence(choices));
  const show = (change: Partial<Choices>) =>
    replaceAddress(toAddress({ ...parseChoices(currentChoices()), ...change }), { toTop: false });
  const { data } = found;
  return (
    <>
      <PageHeader
        title={t("title")}
        intro={t(data?.is_paused ? "introPaused" : "intro")}
        actions={<UsualCostsButton />}
      />
      <BudgetPicker
        choices={choices}
        currency={data?.currency ?? "USD"}
        isPaused={data?.is_paused}
        onChange={show}
      />
      {found.isPending && <Skeleton className="h-96" />}
      {found.isError && <ErrorNotice error={found.error} onRetry={() => void found.refetch()} />}
      {data && !data.ranked_on && (
        <Empty icon={SearchX} title={t(data.is_on ? "soon" : "off")}>
          {data.is_on && t("soonNote")}
        </Empty>
      )}
      {data?.ranked_on && (
        <div className="grid gap-4">
          <p role="status" className="text-sm text-muted">
            {t("ranked", {
              count: data.markets.reduce((sum, market) => sum + market.ranked, 0),
              date: format.dateTime(new Date(data.ranked_on), {
                dateStyle: "medium",
                timeZone: "UTC",
              }),
            })}
          </p>
          {data.is_paused ? (
            <Panel title={t("basket")}>
              <Empty icon={CirclePause} title={t("paused")}>
                <p>{t("pausedWhy")}</p>
              </Empty>
            </Panel>
          ) : (
            <>
              <Basket found={data} weeks={choices.weeks} rankedOn={data.ranked_on} />
              <Opportunities found={data} weeks={choices.weeks} rankedOn={data.ranked_on} />
            </>
          )}
          <ReadyTens ready={data.ready} currency={data.currency} />
          <div className="grid items-start gap-4 xl:grid-cols-2">
            <Grading found={data} />
            {!data.is_paused && <Evidence />}
          </div>
          <Markets found={data} />
          <div className="grid items-start gap-4 lg:grid-cols-2 min-[90rem]:grid-cols-3">
            <Movers title={t("risenWeek")} movers={data.week} currency={data.currency} />
            <Movers
              title={t("risenMonth")}
              note={t("jumpedNote")}
              movers={data.month}
              currency={data.currency}
            />
            <Movers title={t("fallenMonth")} movers={data.fallen} currency={data.currency} />
          </div>
          <Characters found={data} />
          <Method found={data} />
        </div>
      )}
    </>
  );
}

type Shown = { found: Found; weeks: Choices["weeks"]; rankedOn: string };

function Basket({ found, weeks, rankedOn }: Shown) {
  const t = useTranslations("intelligence");
  const money = useMoney();
  const { basket, chosen, currency } = found;
  const period = t(`weeks_${weeks}`);
  return (
    <Panel title={t("basket")} note={t("basketNote")} flush>
      {chosen.length === 0 ? (
        <div className="px-4 pb-4">
          <Empty icon={PiggyBank} title={t("keep")}>
            <p>{t(weeks === "52" ? "keepWhy" : "keepShort", { period })}</p>
          </Empty>
        </div>
      ) : (
        <>
          <div className="px-4 pb-4">
            <StatStrip className="grid-cols-2 lg:grid-cols-4">
              <Stat label={t("cards")} value={chosen.length} note={t("cardsNote")} />
              <Stat
                label={t("spent")}
                value={<bdi>{money(basket.cost, currency)}</bdi>}
                note={t("spentNote")}
              />
              <Stat
                label={t("left")}
                value={<bdi>{money(basket.left, currency)}</bdi>}
                note={t("leftNote")}
              />
              <Stat
                label={t("likeThem", { period })}
                value={<Delta amount={Number(basket.net.middle)} currency={currency} isUnsure />}
                note={t("tenths", {
                  low: money(basket.net.low, currency) ?? "",
                  high: money(basket.net.high, currency) ?? "",
                })}
              />
            </StatStrip>
            <p className="mt-2 text-xs text-pretty text-muted">{t("notForecast")}</p>
          </div>
          <Cards cards={chosen} found={found} weeks={weeks} rankedOn={rankedOn} />
        </>
      )}
    </Panel>
  );
}

function Cards({
  cards,
  found: { currency, has_offers },
  weeks,
  rankedOn,
}: Shown & { cards: Found["chosen"] }) {
  const t = useTranslations("intelligence");
  const [isWhole, setWhole] = useState(false);
  return (
    <>
      <ul className="@container divide-y divide-line border-t border-line">
        {cards.slice(0, isWhole ? undefined : FIRST).map((card) => (
          <OpportunityItem
            key={card.printing.id}
            card={card}
            currency={currency}
            weeks={weeks}
            rankedOn={rankedOn}
            hasOffers={has_offers}
          />
        ))}
      </ul>
      {cards.length > FIRST && (
        <div className="border-t border-line p-3">
          <Button variant="secondary" onClick={() => setWhole(!isWhole)}>
            {isWhole ? t("less") : t("all", { count: cards.length })}
          </Button>
        </div>
      )}
    </>
  );
}

function Opportunities({ found, weeks, rankedOn }: Shown) {
  const t = useTranslations("intelligence");
  const { opportunities, fitting } = found;
  if (opportunities.length === 0) return null;
  return (
    <Panel
      title={t("opportunities")}
      note={t("opportunitiesNote", { count: fitting, shown: opportunities.length })}
      flush
    >
      <Cards cards={opportunities} found={found} weeks={weeks} rankedOn={rankedOn} />
    </Panel>
  );
}

/** Bought raw and sent to PSA. It rests on real sales of graded copies, and on no ranking. */
function Grading({ found: { grading, currency } }: { found: Found }) {
  const t = useTranslations("intelligence");
  const money = useMoney();
  const percent = usePercent();
  return (
    <Panel
      title={t("grading")}
      note={t("gradingNote")}
      flush
      actions={
        <Link href="/worth-buying?kind=average" className="text-sm text-action hover:underline">
          {t("gradingAll")}
        </Link>
      }
    >
      {grading.length === 0 ? (
        <p className="px-4 pb-4 text-sm text-muted">{t("gradingNone")}</p>
      ) : (
        <ul className="@container divide-y divide-line border-t border-line">
          {grading.map(({ printing, price, graded }) => (
            <li
              key={printing.id}
              className="grid items-center gap-x-6 gap-y-2 px-4 py-3 @min-[40rem]:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]"
            >
              <PrintingName printing={printing} />
              <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm @min-[26rem]:grid-cols-4">
                <Figure label="RAW">
                  <bdi>{money(price, currency)}</bdi>
                </Figure>
                <Figure
                  label={t("average")}
                  note={t("chance", { chance: percent(graded.chance ?? 0) })}
                >
                  <Delta amount={Number(graded.average)} currency={currency} />
                </Figure>
                <Figure label="PSA 10" note={t("sales", { count: graded.sales })}>
                  <Delta amount={Number(graded.if_ten)} currency={currency} />
                </Figure>
                <Figure label={t("lower")}>
                  <Delta amount={Number(graded.if_lower)} currency={currency} />
                </Figure>
              </dl>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

/** One dear card or several cheaper ones. */
function Evidence() {
  const t = useTranslations("intelligence");
  const percent = usePercent();
  return (
    <Panel title={t("several")} note={t("severalNote")}>
      <table className="w-full text-sm tabular-nums">
        <thead>
          <tr className="text-xs text-muted">
            {(["count", "worst", "middle", "best", "loss"] as const).map((column) => (
              <th key={column} scope="col" className="py-1.5 pe-2 text-start font-medium">
                {t(`col_${column}`)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {evidence.map((row) => (
            <tr key={row.cards} className="border-t border-line">
              <th scope="row" className="py-1.5 pe-2 text-start font-medium">
                {row.cards}
              </th>
              {[row.low, row.middle, row.high].map((change, index) => (
                <td key={index} className="py-1.5 pe-2">
                  <bdi>{percent(change, true)}</bdi>
                </td>
              ))}
              <td className="py-1.5">{percent(row.loss)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-2 text-xs text-pretty text-muted">{t("severalWhy")}</p>
    </Panel>
  );
}

function Markets({ found: { markets, is_paused } }: { found: Found }) {
  const t = useTranslations("intelligence");
  const language = useLanguageName();
  const change = (value: string | null, label: ReactNode) =>
    value !== null && (
      <span className="inline-flex items-center gap-1">
        <Delta fraction={Number(value)} digits={1} /> {label}
      </span>
    );
  return (
    <section aria-label={t("overview")}>
      <StatStrip className="sm:grid-cols-3">
        {markets.map((market) => (
          <Stat
            key={market.game + market.language}
            label={`${t(market.game === "pokemon" ? "pokemon" : "onePiece")}, ${language(market.language)}`}
            value={
              <span className="flex flex-wrap gap-x-4 text-base">
                {change(market.week, t("inWeek"))}
                {change(market.month, t("inMonth"))}
              </span>
            }
            note={
              is_paused
                ? t("marketRanked", { ranked: market.ranked })
                : t("marketNote", { ranked: market.ranked, worth: market.worth })
            }
          />
        ))}
      </StatStrip>
    </section>
  );
}

function Movers({
  title,
  note,
  movers,
  currency,
}: {
  title: string;
  note?: string;
  movers: Mover[];
  currency: string;
}) {
  const t = useTranslations("intelligence");
  const money = useMoney();
  return (
    <Panel title={title} note={note ?? t("moversNote")} flush>
      {movers.length === 0 ? (
        <p className="px-4 pb-4 text-sm text-muted">{t("noMovers")}</p>
      ) : (
        <ul className="divide-y divide-line border-t border-line">
          {movers.map(({ printing, price, change }) => (
            <li key={printing.id} className="flex items-center justify-between gap-3 px-4 py-2.5">
              <PrintingName printing={printing} />
              <p className="shrink-0 text-end text-sm">
                <bdi className="block">{money(price, currency)}</bdi>
                <Delta fraction={Number(change)} />
              </p>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

/** What people really buy: counted sales of graded copies, by character. */
function Characters({ found: { characters, counted } }: { found: Found }) {
  const t = useTranslations("intelligence");
  const most = Math.max(...characters.map((one) => one.sales.quarter), 1);
  return (
    <Panel title={t("characters")} note={t("charactersNote", { count: counted })} flush>
      {characters.length === 0 ? (
        <p className="px-4 pb-4 text-sm text-muted">{t("charactersNone")}</p>
      ) : (
        <>
          <ol className="@container border-t border-line text-sm">
            {characters.map((one) => (
              <li
                key={one.game + one.name}
                className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-6 gap-y-1 border-b border-line px-4 py-2.5 @min-[40rem]:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)_7rem_11rem]"
              >
                <p className="min-w-0">
                  <bdi className="font-medium wrap-anywhere">{one.name}</bdi>{" "}
                  <span className="text-xs text-muted">
                    {t(one.game === "pokemon" ? "pokemon" : "onePiece")} ·{" "}
                    {t("charactersOf", { count: one.cards })}
                  </span>
                </p>
                <Meter share={one.sales.quarter / most} className="hidden @min-[40rem]:block" />
                <p className="text-end tabular-nums">
                  {t("charactersSales", { count: one.sales.quarter })}
                </p>
                <p className="col-span-2 text-xs text-muted @min-[40rem]:col-span-1 @min-[40rem]:text-end">
                  {one.change !== null && (
                    <>
                      <Delta fraction={Number(one.change)} /> {t("againstGame")}
                    </>
                  )}
                </p>
              </li>
            ))}
          </ol>
          <p className="px-4 py-3 text-xs text-pretty text-muted">{t("charactersWhy")}</p>
        </>
      )}
    </Panel>
  );
}

function Method({ found }: { found: Found }) {
  const t = useTranslations("intelligence");
  const money = useMoney();
  const percent = usePercent();
  const format = useFormatter();
  const { records, currency } = found;
  return (
    <div className="grid items-start gap-4 lg:grid-cols-2">
      <Panel title={t("how")}>
        <div className="grid gap-2 text-sm text-pretty text-muted">
          <p>{t("howScore")}</p>
          <p>{t("howTested")}</p>
          <p>{t("howFailed")}</p>
          <p>
            {t("howLimits", {
              from: money(found.cheapest, currency) ?? "",
              to: money(found.dearest, currency) ?? "",
            })}
          </p>
          <p>{t("howData")}</p>
          <p>{t("notAdvice")}</p>
        </div>
      </Panel>
      <Panel title={t("record")} note={t("recordNote")}>
        {records.length === 0 ? (
          <p className="text-sm text-muted">{t("recordNone")}</p>
        ) : (
          <table className="w-full text-sm tabular-nums">
            <thead>
              <tr className="text-xs text-muted">
                {(["since", "high", "all"] as const).map((column) => (
                  <th key={column} scope="col" className="py-1.5 pe-2 text-start font-medium">
                    {t(`record_${column}`)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {records.map((record) => (
                <tr key={record.ranked_on} className="border-t border-line">
                  <th scope="row" className="py-1.5 pe-2 text-start font-medium">
                    {format.dateTime(new Date(record.ranked_on), {
                      dateStyle: "medium",
                      timeZone: "UTC",
                    })}
                  </th>
                  <td className="py-1.5 pe-2">
                    <bdi>{percent(record.high, true)}</bdi>
                  </td>
                  <td className="py-1.5">
                    <bdi>{percent(record.all, true)}</bdi>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Panel>
    </div>
  );
}
