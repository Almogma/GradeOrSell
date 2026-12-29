"use client";

import { useQuery } from "@tanstack/react-query";
import { SlidersHorizontal } from "lucide-react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useState, type FormEvent } from "react";
import { Button, ButtonLink } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { SelectField, TextField } from "@/components/ui/field";
import { FilterPanel } from "@/components/ui/filter-panel";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { Pager } from "@/components/ui/pager";
import { printing, setLabel, useMoney } from "@/features/cards/describe";
import { CardPicture } from "@/features/cards/picture";
import { collectionList, gameList } from "@/features/cards/queries";
import { useSignedMoney } from "@/features/grading/result";
import { queryOf, SavedFilters } from "@/features/saved-filters/saved-filters";
import type { Opportunity } from "@/lib/api/client";
import { currentChoices, replaceAddress } from "@/lib/address";
import { compareAddress, MOST_COMPARED } from "./comparison";
import { CostsForm } from "./costs-form";
import { useReasons, Verdict } from "./describe";
import {
  amount,
  categories,
  eachLimit,
  limits,
  noFilters,
  PAGE_SIZE,
  parseFilters,
  sorts,
  toAddress,
  type AdviceFilters,
} from "./filters";
import { opportunities, usualCosts } from "./queries";

/** Every ungraded card with what the rules say about it, the most promising first. */
export function OpportunitiesView() {
  const t = useTranslations("advice");
  const filters = parseFilters(useSearchParams());
  const found = useQuery(opportunities(filters));
  const costs = useQuery(usualCosts);
  const [editing, setEditing] = useState(false);
  // Kept while the filters and the page change.
  const [compared, setCompared] = useState<string[]>([]);
  const show = (change: Partial<AdviceFilters>) => {
    const now = parseFilters(currentChoices());
    replaceAddress(toAddress({ ...now, page: 1, ...change }), { toTop: "page" in change });
  };
  const isFiltered = toAddress({ ...filters, sort: "score", page: 1 }) !== "/opportunities";
  const total = found.data?.total ?? 0;
  const needsCosts = costs.data?.grading_fee === null;

  return (
    <>
      <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div className="max-w-2xl min-w-0">
          <h1 className="label-type text-3xl">{t("title")}</h1>
          <p className="mt-2 text-muted">{t("intro")}</p>
        </div>
        {costs.data && !needsCosts && (
          <div className="flex flex-wrap gap-3">
            <Button variant="secondary" onClick={() => setEditing(true)}>
              <SlidersHorizontal size={18} aria-hidden="true" />
              {t("costs")}
            </Button>
            <ButtonLink href="/price-checks">{t("lookUp")}</ButtonLink>
          </div>
        )}
      </div>
      {costs.data && (
        <Dialog open={editing} onOpenChange={setEditing} title={t("costs")}>
          <CostsForm costs={costs.data} onDone={() => setEditing(false)} />
        </Dialog>
      )}

      {found.data && total === 0 && !isFiltered ? (
        <p className="text-muted">{t("empty")}</p>
      ) : (
        <>
          {needsCosts && (
            <div className="mb-6 flex max-w-2xl flex-wrap items-center gap-4 rounded-xl border border-line bg-surface p-5">
              <p className="min-w-0 flex-1 basis-64">{t("needsCosts")}</p>
              <Button onClick={() => setEditing(true)}>{t("enterCosts")}</Button>
            </div>
          )}
          <SavedFilters
            list="opportunities"
            current={queryOf(toAddress({ ...filters, page: 1 }))}
            onOpen={(query) => show(parseFilters(new URLSearchParams(query)))}
          />
          <Filters
            key={limits.map((name) => filters[name]).join("/")}
            filters={filters}
            counts={found.data?.counts ?? {}}
            onChange={show}
          />
          {found.isPending && <Skeleton className="h-96" />}
          {found.isError && (
            <ErrorNotice error={found.error} onRetry={() => void found.refetch()} />
          )}
          {found.data && total === 0 && (
            <div className="flex flex-wrap items-center gap-4 py-8">
              <p className="text-muted">{t("noMatch")}</p>
              <Button variant="secondary" onClick={() => show(noFilters)}>
                {t("clear")}
              </Button>
            </div>
          )}
          {found.data && total > 0 && (
            <>
              <p className="mb-3 text-sm text-muted" role="status">
                {t("count", { count: total })}
              </p>
              <ul className="divide-y divide-line overflow-hidden rounded-xl border border-line bg-surface">
                {found.data.items.map((item) => (
                  <Row
                    key={item.card.id}
                    item={item}
                    isCompared={compared.includes(item.card.id)}
                    canCompare={compared.length < MOST_COMPARED}
                    onCompare={(isCompared) =>
                      setCompared(
                        isCompared
                          ? [...compared, item.card.id]
                          : compared.filter((id) => id !== item.card.id),
                      )
                    }
                  />
                ))}
              </ul>
              {compared.length > 0 && (
                <div className="sticky bottom-20 z-10 mt-4 flex flex-wrap items-center gap-3 rounded-xl border border-control bg-surface p-3 lg:bottom-4">
                  <p className="min-w-0 flex-1 text-sm" role="status">
                    {t("compared", { count: compared.length, most: MOST_COMPARED })}
                  </p>
                  <Button variant="quiet" onClick={() => setCompared([])}>
                    {t("compareNone")}
                  </Button>
                  {compared.length > 1 && (
                    <ButtonLink href={compareAddress(compared)}>{t("compare")}</ButtonLink>
                  )}
                </div>
              )}
              <Pager
                page={filters.page}
                pages={Math.ceil(total / PAGE_SIZE)}
                onChange={(page) => show({ page })}
              />
            </>
          )}
        </>
      )}
    </>
  );
}

function Filters({
  filters,
  counts,
  onChange,
}: {
  filters: AdviceFilters;
  counts: Record<string, number>;
  onChange: (change: Partial<AdviceFilters>) => void;
}) {
  const t = useTranslations();
  const collections = useQuery(collectionList);
  const games = useQuery(gameList);
  const apply = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    onChange(eachLimit((name) => amount(String(form.get(name)))));
  };
  const active = [filters.game, filters.collection, ...limits.map((name) => filters[name])].filter(
    Boolean,
  ).length;
  return (
    <div className="mb-5 grid grid-cols-2 gap-3 lg:grid-cols-4">
      <SelectField
        label={t("advice.category")}
        value={filters.category}
        onChange={(event) =>
          onChange({ category: event.target.value as AdviceFilters["category"] })
        }
      >
        <option value="">{t("cards.allStates")}</option>
        {categories.map((name) => (
          <option key={name} value={name}>
            {t("advice.option", { name: t(`advice.${name}`), count: counts[name] ?? 0 })}
          </option>
        ))}
      </SelectField>
      <SelectField
        label={t("cards.sort")}
        value={filters.sort}
        onChange={(event) => onChange({ sort: event.target.value as AdviceFilters["sort"] })}
      >
        {sorts.map((sort) => (
          <option key={sort} value={sort}>
            {t(`advice.sort_${sort}`)}
          </option>
        ))}
      </SelectField>
      <FilterPanel active={active}>
        <SelectField
          label={t("cards.game")}
          value={filters.game}
          onChange={(event) => onChange({ game: event.target.value })}
        >
          <option value="">{t("cards.allGames")}</option>
          {games.data?.map(({ slug, name }) => (
            <option key={slug} value={slug}>
              {name}
            </option>
          ))}
        </SelectField>
        <SelectField
          label={t("cards.collection")}
          value={filters.collection}
          onChange={(event) => onChange({ collection: event.target.value })}
        >
          <option value="">{t("cards.allCollections")}</option>
          {collections.data?.map(({ id, name }) => (
            <option key={id} value={id}>
              {name}
            </option>
          ))}
        </SelectField>
        <details
          open={limits.some((name) => filters[name])}
          className="col-span-2 text-sm lg:col-span-4"
        >
          <summary className="min-h-11 cursor-pointer content-center font-semibold">
            {t("advice.limits")}
          </summary>
          <form
            onSubmit={apply}
            className="grid max-w-3xl grid-cols-2 gap-3 sm:grid-cols-3"
            autoComplete="off"
          >
            {limits.map((name) => (
              <TextField
                key={name}
                label={t(`advice.${name}`)}
                name={name}
                defaultValue={filters[name]}
                inputMode="decimal"
                dir="ltr"
              />
            ))}
            <Button type="submit" variant="secondary" className="justify-self-start">
              {t("advice.apply")}
            </Button>
          </form>
        </details>
      </FilterPanel>
    </div>
  );
}

function Row({
  item: { card: owned, copies, result },
  isCompared,
  canCompare,
  onCompare,
}: {
  item: Opportunity;
  isCompared: boolean;
  canCompare: boolean;
  onCompare: (isCompared: boolean) => void;
}) {
  const t = useTranslations("advice");
  const money = useMoney();
  const { currency, advice } = result;
  const signed = useSignedMoney(currency);
  const reasons = useReasons(currency)(advice);
  const { card } = owned;
  const gain = advice.expectation?.versus_raw;
  const raw = money(result.raw_value, currency);
  return (
    <li className="flex">
      <label className="flex shrink-0 cursor-pointer items-center ps-4 pe-1">
        <span className="sr-only">{t("compareCard", { name: card.name })}</span>
        <input
          type="checkbox"
          className="size-5 accent-action"
          checked={isCompared}
          disabled={!isCompared && !canCompare}
          onChange={(event) => onCompare(event.target.checked)}
        />
      </label>
      <Link
        href={`/cards/${owned.id}`}
        className="flex min-w-0 flex-1 items-center gap-3 px-4 py-2 hover:bg-raised"
      >
        <CardPicture item={owned} />
        <span className="grid min-w-0 flex-1 gap-x-6 gap-y-1 sm:grid-cols-[minmax(0,4fr)_minmax(0,5fr)_minmax(0,2fr)] sm:items-center">
          <span className="min-w-0">
            <bdi className="font-semibold break-words">{card.name}</bdi>{" "}
            <bdi className="text-sm text-muted">{card.number}</bdi>
            <span className="block text-sm break-words text-muted">
              <bdi>{[setLabel(card), printing(card)].filter(Boolean).join(" · ")}</bdi>
            </span>
          </span>
          <span className="min-w-0 text-sm">
            <Verdict category={advice.category} />
            {advice.score !== null && (
              <span className="text-muted"> · {t("scoreShort", { score: advice.score })}</span>
            )}
            <span className="block text-muted">{reasons[0]}</span>
          </span>
          <span className="flex flex-wrap justify-between gap-x-3 text-sm sm:block sm:text-end">
            {gain && (
              <span className="font-semibold sm:block">
                <span className="sr-only">{t("gain")}: </span>
                <bdi>{signed(gain)}</bdi>
              </span>
            )}
            {raw && <span className="text-muted sm:block">{t("raw", { amount: raw })}</span>}
            {copies > 1 && (
              <span className="text-muted sm:block">{t("copies", { count: copies })}</span>
            )}
          </span>
        </span>
      </Link>
    </li>
  );
}
