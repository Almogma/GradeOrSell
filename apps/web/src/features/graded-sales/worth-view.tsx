"use client";

import { useQuery } from "@tanstack/react-query";
import { ChevronRight, TrendingUp } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import Link from "next/link";
import { useState } from "react";
import { Delta } from "@/components/ui/delta";
import { Empty } from "@/components/ui/empty";
import { Meter } from "@/components/ui/meter";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { PageHeader } from "@/components/ui/page-header";
import { Panel } from "@/components/ui/panel";
import { Select } from "@/components/ui/select";
import { Stat, StatStrip } from "@/components/ui/stat";
import { UsualCostsButton } from "@/features/advice/usual-costs-button";
import { useMoney } from "@/features/cards/describe";
import { gameList } from "@/features/cards/queries";
import type { WorthRow } from "@/lib/api/client";
import { PriceRow } from "./price-row";
import { worthGrading, type WorthFilters } from "./queries";
import { Attribution } from "./sources";

const sorts = ["return", "gain"] as const satisfies WorthFilters["sort"][];
const groups = ["safe", "likely", "promising"] as const satisfies WorthRow["verdict"][];
/** Why a card is not here, with the place that shows more about it. */
const left = [
  { key: "no_shares", href: "/graded-prices?state=pays" },
  { key: "unsure", href: "/graded-prices?state=may_pay" },
  { key: "unlikely", href: "/graded-prices?state=pays" },
  { key: "unknown", href: "/graded-prices?state=unknown" },
] as const;

/** Only what is worth sending. Everything else is one line at the end. */
export function WorthView() {
  const t = useTranslations("worthGrading");
  const cards = useTranslations("cards");
  const format = useFormatter();
  const money = useMoney();
  const [filters, setFilters] = useState<WorthFilters>({ game: "", sort: "return" });
  const games = useQuery(gameList);
  const found = useQuery(worthGrading(filters));
  const rows = found.data?.items ?? [];
  const counts: Partial<Record<WorthRow["verdict"], number>> = found.data?.counts ?? {};
  const percent = (part: string) =>
    format.number(Number(part), { style: "percent", maximumFractionDigits: 0 });
  const inGroup = (name: string) => rows.filter(({ verdict }) => verdict === name);

  return (
    <>
      <PageHeader
        title={t("title")}
        intro={t("intro")}
        actions={
          <>
            <Select
              label={cards("game")}
              value={filters.game}
              isActive={filters.game !== ""}
              onChange={(event) => setFilters({ ...filters, game: event.target.value })}
            >
              <option value="">{cards("allGames")}</option>
              {games.data?.map(({ slug, name }) => (
                <option key={slug} value={slug}>
                  {name}
                </option>
              ))}
            </Select>
            <Select
              label={t("sort")}
              value={filters.sort}
              onChange={(event) =>
                setFilters({ ...filters, sort: event.target.value as WorthFilters["sort"] })
              }
            >
              {sorts.map((name) => (
                <option key={name} value={name}>
                  {t(`sort_${name}`)}
                </option>
              ))}
            </Select>
            <UsualCostsButton />
          </>
        }
      />
      {found.isPending && <Skeleton className="h-96" />}
      {found.isError && <ErrorNotice error={found.error} onRetry={() => void found.refetch()} />}
      {found.data && (
        <div className="grid gap-4">
          {rows.length === 0 ? (
            <Empty icon={TrendingUp} title={t("empty")} />
          ) : (
            <>
              <StatStrip className="grid-cols-2 lg:grid-cols-4">
                <Stat
                  label={t("worthSending")}
                  value={format.number(found.data.copies)}
                  note={t("worthSendingNote", {
                    count: inGroup("safe").length + inGroup("likely").length,
                  })}
                />
                <Stat
                  label={t("totalCost")}
                  value={money(found.data.cost, found.data.currency) ?? "–"}
                  note={t("included")}
                />
                <Stat
                  label={t("safe")}
                  value={cards("cardCount", { count: inGroup("safe").length })}
                  note={t("safeHint")}
                />
                <Stat
                  label={t("likely")}
                  value={cards("cardCount", { count: inGroup("likely").length })}
                  note={
                    inGroup("promising").length > 0
                      ? t("likelyAndPending", { count: inGroup("promising").length })
                      : t("likelyHint")
                  }
                />
              </StatStrip>
              {groups.map((group) => (
                <Group key={group} name={group} rows={inGroup(group)} />
              ))}
              <p className="max-w-prose text-xs text-muted">
                {t("sharesNote", { share: percent(rows[0]?.share_of_rate ?? "0") })} {t("assumed")}
              </p>
              <Attribution
                keys={rows.flatMap(({ price }) => price.prices.map(({ source }) => source))}
              />
            </>
          )}
          <Left counts={counts} />
        </div>
      )}
    </>
  );
}

function Group({ name, rows }: { name: (typeof groups)[number]; rows: WorthRow[] }) {
  const t = useTranslations("worthGrading");
  const format = useFormatter();
  const money = useMoney();
  if (rows.length === 0) return null;
  const percent = (fraction: string) =>
    format.number(Number(fraction), { style: "percent", maximumFractionDigits: 0 });
  return (
    <Panel
      title={
        <>
          {t(name)} <span className="font-normal text-muted">{rows.length}</span>
        </>
      }
      {...(name === "promising" && { note: t("promisingHint") })}
      flush
    >
      <ul className="divide-y divide-line border-t border-line">
        {rows.map(({ price, shares, average, average_return, needed_share, cost }) => (
          <PriceRow key={price.card.id} price={price}>
            <dl className="grid grid-cols-2 gap-x-4 gap-y-1.5 lg:grid-cols-1">
              <div>
                {average ? (
                  <>
                    <dt className="caption">{t("average")}</dt>
                    <dd className="font-semibold">
                      <Delta
                        amount={Number(average)}
                        fraction={average_return === null ? undefined : Number(average_return)}
                        currency={price.currency}
                      />
                    </dd>
                  </>
                ) : needed_share ? (
                  <>
                    <dt className="caption">{t("chanceNeeded")}</dt>
                    <dd className="font-semibold">{percent(needed_share)}</dd>
                  </>
                ) : (
                  <>
                    {/* A 9 pays already, so no chance of a 10 is needed. */}
                    <dt className="caption">{t("average")}</dt>
                    <dd className="text-xs text-muted">{t("averagePending")}</dd>
                  </>
                )}
              </div>
              <div>
                {shares ? (
                  <>
                    <dt className="sr-only">{t("gemRate")}</dt>
                    <dd className="text-xs text-muted">
                      {t.rich("gemOf", {
                        share: () => (
                          <bdi className="font-medium text-ink">{percent(shares.ten)}</bdi>
                        ),
                      })}
                      <Meter
                        share={Number(shares.ten)}
                        color="bg-grade-ten"
                        className="mt-1 max-w-40"
                      />
                    </dd>
                  </>
                ) : (
                  <>
                    <dt className="sr-only">{t("cost")}</dt>
                    <dd className="text-xs text-muted">
                      {t("costOf", { cost: money(cost, price.currency) ?? "–" })}
                    </dd>
                  </>
                )}
              </div>
            </dl>
          </PriceRow>
        ))}
      </ul>
    </Panel>
  );
}

function Left({ counts }: { counts: Partial<Record<WorthRow["verdict"], number>> }) {
  const t = useTranslations("worthGrading");
  const shown = left.filter(({ key }) => counts[key]);
  if (shown.length === 0) return null;
  return (
    <Panel title={t("left")} flush>
      <ul className="divide-y divide-line border-t border-line text-sm">
        {shown.map(({ key, href }) => (
          <li key={key}>
            <Link
              href={href}
              className="flex min-h-9 items-center justify-between gap-3 px-4 py-1.5 text-muted hover:bg-raised hover:text-ink"
            >
              {t(`left_${key}`, { count: counts[key] ?? 0 })}
              <ChevronRight size={15} aria-hidden="true" className="shrink-0 rtl:-scale-x-100" />
            </Link>
          </li>
        ))}
      </ul>
    </Panel>
  );
}
