"use client";

import { useQuery } from "@tanstack/react-query";
import { SearchX } from "lucide-react";
import { useTranslations } from "next-intl";
import { useSearchParams } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Empty } from "@/components/ui/empty";
import { FilterBar } from "@/components/ui/filter-bar";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { PageHeader } from "@/components/ui/page-header";
import { Pager } from "@/components/ui/pager";
import { Select } from "@/components/ui/select";
import { UsualCostsButton } from "@/features/advice/usual-costs-button";
import { useMoney } from "@/features/cards/describe";
import { gameList } from "@/features/cards/queries";
import { currentChoices, replaceAddress } from "@/lib/address";
import type { GradedPriceRow } from "@/lib/api/client";
import { GradingState } from "./grade-price";
import {
  noFilters,
  PAGE_SIZE,
  parseFilters,
  sorts,
  states,
  toAddress,
  type PriceFilters,
} from "./price-filters";
import { PriceRow } from "./price-row";
import { ProgressNote } from "./progress-note";
import { gradedPrices } from "./queries";
import { Attribution } from "./sources";

/** Every ungraded card with what its top grades sell for. Nobody has to look anything up. */
export function GradedPricesView() {
  const t = useTranslations("gradedPrices");
  const cards = useTranslations("cards");
  const games = useQuery(gameList);
  const filters = parseFilters(useSearchParams());
  const found = useQuery(gradedPrices(filters));
  const show = (change: Partial<PriceFilters>) =>
    replaceAddress(toAddress({ ...parseFilters(currentChoices()), page: 1, ...change }), {
      toTop: "page" in change,
    });
  const counts: Partial<Record<GradedPriceRow["state"], number>> = found.data?.counts ?? {};
  const unknown = counts.unknown ?? 0;
  const pays = (counts.pays_at_9 ?? 0) + (counts.pays_at_10 ?? 0);
  const mayPay = counts.may_pay ?? 0;
  const all = pays + mayPay + unknown + (counts.does_not_pay ?? 0);
  const rows = found.data?.items ?? [];

  const isFiltered = Boolean(filters.q || filters.game || filters.state);
  const inState = { pays, may_pay: mayPay, does_not_pay: counts.does_not_pay ?? 0, unknown };

  return (
    <>
      <PageHeader title={t("title")} intro={t("intro")} actions={<UsualCostsButton />} />
      <ProgressNote />
      <FilterBar
        q={filters.q}
        placeholder={t("search")}
        onSearch={(q) => show({ q })}
        active={[filters.game, filters.state].filter(Boolean).length}
        onClear={() => show({ ...noFilters, sort: filters.sort })}
      >
        <Select
          label={t("show")}
          value={filters.state}
          isActive={filters.state !== ""}
          className="lg:w-52!"
          onChange={(event) => show({ state: event.target.value as PriceFilters["state"] })}
        >
          <option value="">{t("all")}</option>
          {states.map((state) => (
            <option key={state} value={state}>
              {t("option", { name: t(`show_${state}`), count: inState[state] })}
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
          onChange={(event) => show({ sort: event.target.value as PriceFilters["sort"] })}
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
            {t("summary", { known: all - unknown, all, pays, mayPay })}
          </p>
          {rows.length === 0 ? (
            <Empty icon={SearchX} title={t("empty")}>
              {isFiltered && (
                <Button variant="secondary" onClick={() => show(noFilters)}>
                  {t("clear")}
                </Button>
              )}
            </Empty>
          ) : (
            <ul className="divide-y divide-line overflow-hidden panel">
              {rows.map((row) => (
                <Row key={row.card.id} row={row} />
              ))}
            </ul>
          )}
          <Attribution keys={rows.flatMap((row) => row.prices.map((price) => price.source))} />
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

function Row({ row }: { row: GradedPriceRow }) {
  const t = useTranslations("gradedPrices");
  const money = useMoney();
  const { company, currency, state, why } = row;
  const [ten] = row.prices;
  const needed = money(row.needed, currency);
  return (
    <PriceRow price={row}>
      <GradingState state={state} company={company} />
      {state === "unknown" && why && (
        <span className="mt-0.5 block text-xs text-muted">{t(`why_${why}`)}</span>
      )}
      {(state === "unknown" || state === "does_not_pay") && needed && (
        <span className="mt-0.5 block text-xs text-muted">
          {t.rich("needed", {
            grade: () => <bdi>{`${company} ${ten?.grade}`}</bdi>,
            amount: () => <bdi>{needed}</bdi>,
          })}
        </span>
      )}
    </PriceRow>
  );
}
