"use client";

import { useQuery } from "@tanstack/react-query";
import { SearchX } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import type { ReactNode } from "react";
import { Badge, type Tone } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Delta } from "@/components/ui/delta";
import { Empty } from "@/components/ui/empty";
import { FilterBar } from "@/components/ui/filter-bar";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { PageHeader } from "@/components/ui/page-header";
import { Pager } from "@/components/ui/pager";
import { Select } from "@/components/ui/select";
import { Stat, StatStrip } from "@/components/ui/stat";
import { useReasons } from "@/features/advice/describe";
import { UsualCostsButton } from "@/features/advice/usual-costs-button";
import { CardLine } from "@/features/cards/card-line";
import { useMoney } from "@/features/cards/describe";
import { collectionList, gameList } from "@/features/cards/queries";
import { currentChoices, replaceAddress } from "@/lib/address";
import type { components } from "@/lib/api/schema";
import { ListingButton } from "./listing-dialog";
import { worthSelling } from "./queries";
import {
  leasts,
  noFilters,
  PAGE_SIZE,
  parseFilters,
  sorts,
  states,
  toAddress,
  type SellFilters,
} from "./worth-filters";

type SellRow = components["schemas"]["SellRow"];
type SellTotal = components["schemas"]["SellTotal"];

const tones: Record<SellRow["state"], Tone> = {
  sell: "good",
  consider: "accent",
  keep: "neutral",
  check: "warn",
  grade: "accent",
  open: "neutral",
  too_little: "neutral",
  unknown: "neutral",
};
/** The four that can lead to a sale. The others are in the choice of what to show. */
const summed = ["sell", "consider", "check", "keep"] as const;

/** The ungraded cards to think of selling, with what one sale leaves and what speaks for it. */
export function WorthSellingView() {
  const t = useTranslations("worthSelling");
  const cards = useTranslations("cards");
  const money = useMoney();
  const games = useQuery(gameList);
  const collections = useQuery(collectionList);
  const filters = parseFilters(useSearchParams());
  const found = useQuery(worthSelling(filters));
  const show = (change: Partial<SellFilters>) =>
    replaceAddress(toAddress({ ...parseFilters(currentChoices()), page: 1, ...change }), {
      toTop: "page" in change,
    });
  const totals: Partial<Record<SellRow["state"], SellTotal>> = found.data?.totals ?? {};
  const currency = found.data?.currency ?? "USD";
  const rows = found.data?.items ?? [];
  const active = [filters.game, filters.collection, filters.state, filters.least].filter(Boolean);

  return (
    <>
      <PageHeader title={t("title")} intro={t("intro")} actions={<UsualCostsButton />} />
      {found.data && (
        <StatStrip className="mb-4 grid-cols-2 lg:grid-cols-4">
          {summed.map((state) => (
            <Stat
              key={state}
              label={t(state)}
              value={money(totals[state]?.net ?? "0", currency)}
              note={
                <>
                  {t("copies", { count: totals[state]?.copies ?? 0 })} · {t(`${state}Hint`)}
                </>
              }
            />
          ))}
        </StatStrip>
      )}
      <FilterBar
        q={filters.q}
        placeholder={t("search")}
        onSearch={(q) => show({ q })}
        active={active.length}
        onClear={() => show({ ...noFilters, sort: filters.sort })}
      >
        <Select
          label={t("show")}
          value={filters.state}
          isActive={filters.state !== ""}
          className="lg:w-52!"
          onChange={(event) => show({ state: event.target.value as SellFilters["state"] })}
        >
          <option value="">{t("both")}</option>
          {states.map((state) => (
            <option key={state} value={state}>
              {t("option", { name: t(state), count: totals[state]?.copies ?? 0 })}
            </option>
          ))}
        </Select>
        <Select
          label={t("least")}
          value={filters.least}
          isActive={filters.least !== ""}
          className="lg:w-44!"
          onChange={(event) => show({ least: event.target.value as SellFilters["least"] })}
        >
          <option value="">{t("anyAmount")}</option>
          {leasts.map((amount) => (
            <option key={amount} value={amount}>
              {t("from", { amount: money(amount, currency) ?? amount })}
            </option>
          ))}
        </Select>
        <Select
          label={cards("collection")}
          value={filters.collection}
          isActive={filters.collection !== ""}
          onChange={(event) => show({ collection: event.target.value })}
        >
          <option value="">{cards("allCollections")}</option>
          {collections.data?.map(({ id, name }) => (
            <option key={id} value={id}>
              {name}
            </option>
          ))}
        </Select>
        <Select
          label={cards("game")}
          value={filters.game}
          isActive={filters.game !== ""}
          onChange={(event) => show({ game: event.target.value })}
        >
          <option value="">{cards("allGames")}</option>
          {games.data?.map(({ slug, name }) => (
            <option key={slug} value={slug}>
              {name}
            </option>
          ))}
        </Select>
        <Select
          label={cards("sort")}
          value={filters.sort}
          className="lg:ms-auto lg:w-52!"
          onChange={(event) => show({ sort: event.target.value as SellFilters["sort"] })}
        >
          {sorts.map((sort) => (
            <option key={sort} value={sort}>
              {t(`sort_${sort}`)}
            </option>
          ))}
        </Select>
      </FilterBar>
      {found.isPending && <Skeleton className="h-96" />}
      {found.isError && <ErrorNotice error={found.error} onRetry={() => void found.refetch()} />}
      {found.data && (
        <>
          <p className="mb-3 text-sm text-muted" role="status">
            {cards("cardCount", { count: found.data.total })}
          </p>
          {rows.length === 0 ? (
            <Empty icon={SearchX} title={t("empty")}>
              {(active.length > 0 || filters.q) && (
                <Button variant="secondary" onClick={() => show(noFilters)}>
                  {t("clear")}
                </Button>
              )}
            </Empty>
          ) : (
            <ul className="divide-y divide-line overflow-hidden panel">
              {rows.map((row) => (
                <Row key={row.card.id} row={row} currency={currency} />
              ))}
            </ul>
          )}
          <p className="mt-3 max-w-prose text-xs text-muted">{t("note")}</p>
          <Pager
            page={filters.page}
            pages={Math.ceil(found.data.total / PAGE_SIZE)}
            onChange={(page) => show({ page })}
          />
        </>
      )}
    </>
  );
}

function Row({ row, currency }: { row: SellRow; currency: string }) {
  const t = useTranslations("worthSelling");
  const format = useFormatter();
  const money = useMoney();
  const reasons = useReasons(currency);
  const { state, signals, doubts } = row;
  // A price in doubt is no reason to sell, so neither it nor its movement gets a colour.
  const isUnsure = state === "check";
  const change = (fraction: string | null) =>
    fraction === null ? (
      <Unknown />
    ) : (
      <Delta fraction={Number(fraction)} digits={1} isUnsure={isUnsure} />
    );
  return (
    <li className="transition-colors hover:bg-raised xl:flex xl:items-center">
      <Link
        href={`/cards/${row.card.id}`}
        className="grid min-w-0 grow items-center gap-x-6 gap-y-3 px-4 py-3 lg:grid-cols-[minmax(0,1fr)_22rem_13rem] xl:grid-cols-[minmax(0,1fr)_27rem_12rem] 3xl:grid-cols-[minmax(0,1fr)_50rem_30rem]"
      >
        <CardLine card={row.card} copies={row.copies} />
        <dl className="grid grid-cols-3 gap-x-4 gap-y-2 text-sm xl:grid-cols-5">
          <Figure label={t("net")}>
            <bdi className={isUnsure ? "text-muted" : "font-semibold"}>
              {money(row.net, currency) ?? <Unknown />}
            </bdi>
          </Figure>
          <Figure label={t("raw")}>
            <bdi>{money(row.raw_value, currency) ?? <Unknown />}</bdi>
          </Figure>
          <Figure label={t("days", { days: 30 })}>{change(row.change_30)}</Figure>
          <Figure label={t("days", { days: 90 })}>{change(row.change_90)}</Figure>
          <Figure label={t("ofHigh")}>
            {row.of_high === null ? (
              <Unknown />
            ) : (
              <bdi>
                {format.number(Number(row.of_high), {
                  style: "percent",
                  maximumFractionDigits: 0,
                })}
              </bdi>
            )}
          </Figure>
        </dl>
        <div className="min-w-0 text-sm">
          <Badge tone={tones[state]}>{t(state)}</Badge>
          <ul className="mt-1 grid gap-0.5 text-xs text-muted">
            {isUnsure
              ? reasons({ reasons: doubts }).map((text) => <li key={text}>{text}</li>)
              : signals.map((signal) => <li key={signal}>{t(`why_${signal}`)}</li>)}
            {state === "consider" && <li>{t("gradingOpen")}</li>}
          </ul>
        </div>
      </Link>
      <div className="px-4 pb-3 xl:py-3 xl:ps-0">
        <ListingButton item={row.card} />
      </div>
    </li>
  );
}

function Figure({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="caption">{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}

function Unknown() {
  const t = useTranslations("worthSelling");
  return <span className="text-xs text-muted">{t("notKnown")}</span>;
}
