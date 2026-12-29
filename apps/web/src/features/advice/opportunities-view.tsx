"use client";

import { useQuery } from "@tanstack/react-query";
import { ListChecks, SearchX, SlidersHorizontal } from "lucide-react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useState, type FormEvent } from "react";
import { Button, ButtonLink } from "@/components/ui/button";
import { Delta } from "@/components/ui/delta";
import { Dialog } from "@/components/ui/dialog";
import { Empty } from "@/components/ui/empty";
import { TextField } from "@/components/ui/field";
import { FilterBar } from "@/components/ui/filter-bar";
import { Meter } from "@/components/ui/meter";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { PageHeader } from "@/components/ui/page-header";
import { Pager } from "@/components/ui/pager";
import { Select } from "@/components/ui/select";
import { printing, setLabel, useMoney } from "@/features/cards/describe";
import { CardPicture } from "@/features/cards/picture";
import { collectionList, gameList } from "@/features/cards/queries";
import { queryOf, SavedFilters } from "@/features/saved-filters/saved-filters";
import { currentChoices, replaceAddress } from "@/lib/address";
import type { Opportunity } from "@/lib/api/client";
import { cn } from "@/lib/cn";
import { compareAddress, MOST_COMPARED } from "./comparison";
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
import { opportunities } from "./queries";
import { UsualCostsButton } from "./usual-costs-button";

/** Every ungraded card with what the rules say about it, the most promising first. */
export function OpportunitiesView() {
  const t = useTranslations("advice");
  const cards = useTranslations("cards");
  const filters = parseFilters(useSearchParams());
  const found = useQuery(opportunities(filters));
  // Kept while the filters and the page change.
  const [compared, setCompared] = useState<string[]>([]);
  const show = (change: Partial<AdviceFilters>) => {
    const now = parseFilters(currentChoices());
    replaceAddress(toAddress({ ...now, page: 1, ...change }), { toTop: "page" in change });
  };
  const isFiltered = toAddress({ ...filters, sort: "score", page: 1 }) !== "/opportunities";
  const total = found.data?.total ?? 0;

  const clear = () => show({ ...noFilters, sort: filters.sort });

  return (
    <>
      <PageHeader title={t("title")} intro={t("intro")} actions={<UsualCostsButton />} />
      {found.data && total === 0 && !isFiltered ? (
        <Empty icon={ListChecks} title={t("empty")}>
          <ButtonLink href="/cards/new">{t("addCard")}</ButtonLink>
        </Empty>
      ) : (
        <>
          <Filters
            filters={filters}
            counts={found.data?.counts ?? {}}
            onChange={show}
            onClear={clear}
          />
          <div className="mb-3 flex flex-wrap items-center gap-x-3 gap-y-2">
            <p className="text-sm text-muted" role="status">
              {found.data && t("count", { count: total })}
            </p>
            <SavedFilters
              list="opportunities"
              current={queryOf(toAddress({ ...filters, page: 1 }))}
              onOpen={(query) => show(parseFilters(new URLSearchParams(query)))}
            />
          </div>
          {found.isPending && <Skeleton className="h-96" />}
          {found.isError && (
            <ErrorNotice error={found.error} onRetry={() => void found.refetch()} />
          )}
          {found.data && total === 0 && (
            <Empty icon={SearchX} title={t("noMatch")}>
              <Button variant="secondary" onClick={clear}>
                {t("clear")}
              </Button>
            </Empty>
          )}
          {found.data && total > 0 && (
            <>
              <table className="w-full border-separate border-spacing-0 panel text-sm">
                <caption className="sr-only">{t("title")}</caption>
                <thead>
                  <tr className="text-xs text-muted *:sticky *:top-13 *:z-10 *:bg-raised *:px-2 *:py-2 *:font-medium">
                    <th scope="col" className="w-11 rounded-ss-xl">
                      <span className="sr-only">{t("compare")}</span>
                    </th>
                    <th scope="col" className="text-start">
                      {cards("card")}
                    </th>
                    <th scope="col" className="text-start max-md:hidden">
                      {t("category")}
                    </th>
                    <th scope="col" className="text-end max-lg:hidden">
                      {t("score")}
                    </th>
                    <th scope="col" className="text-end max-lg:hidden">
                      {t("rawValue")}
                    </th>
                    <th scope="col" className="rounded-se-xl pe-4! text-end">
                      {t("gain")}
                    </th>
                  </tr>
                </thead>
                <tbody>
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
                </tbody>
              </table>
              <Pager
                page={filters.page}
                pages={Math.ceil(total / PAGE_SIZE)}
                onChange={(page) => show({ page })}
              />
              {compared.length > 0 && (
                <section
                  aria-label={t("compare")}
                  className="sticky bottom-3 z-20 mx-auto mt-4 flex w-fit max-w-full animate-enter flex-wrap items-center gap-2 overlay p-2 max-lg:bottom-20"
                >
                  <p className="px-2 text-sm font-medium" role="status">
                    {t("compared", { count: compared.length, most: MOST_COMPARED })}
                  </p>
                  {compared.length > 1 && (
                    <ButtonLink href={compareAddress(compared)}>{t("compare")}</ButtonLink>
                  )}
                  <Button variant="quiet" onClick={() => setCompared([])}>
                    {t("compareNone")}
                  </Button>
                </section>
              )}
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
  onClear,
}: {
  filters: AdviceFilters;
  counts: Record<string, number>;
  onChange: (change: Partial<AdviceFilters>) => void;
  onClear: () => void;
}) {
  const t = useTranslations();
  const collections = useQuery(collectionList);
  const games = useQuery(gameList);
  const [limiting, setLimiting] = useState(false);
  const limited = limits.filter((name) => filters[name]).length;
  const active =
    [filters.category, filters.game, filters.collection].filter(Boolean).length + limited;
  const apply = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    onChange(eachLimit((name) => amount(String(form.get(name)))));
    setLimiting(false);
  };
  return (
    <FilterBar active={active} onClear={onClear}>
      <Select
        label={t("advice.category")}
        value={filters.category}
        isActive={filters.category !== ""}
        className="lg:w-56!"
        onChange={(event) =>
          onChange({ category: event.target.value as AdviceFilters["category"] })
        }
      >
        <option value="">{t("advice.allCategories")}</option>
        {categories.map((name) => (
          <option key={name} value={name}>
            {t("advice.option", { name: t(`advice.${name}`), count: counts[name] ?? 0 })}
          </option>
        ))}
      </Select>
      <Select
        label={t("cards.game")}
        value={filters.game}
        isActive={filters.game !== ""}
        onChange={(event) => onChange({ game: event.target.value })}
      >
        <option value="">{t("cards.allGames")}</option>
        {games.data?.map(({ slug, name }) => (
          <option key={slug} value={slug}>
            {name}
          </option>
        ))}
      </Select>
      <Select
        label={t("cards.collection")}
        value={filters.collection}
        isActive={filters.collection !== ""}
        onChange={(event) => onChange({ collection: event.target.value })}
      >
        <option value="">{t("cards.allCollections")}</option>
        {collections.data?.map(({ id, name }) => (
          <option key={id} value={id}>
            {name}
          </option>
        ))}
      </Select>
      <Button
        variant="secondary"
        className={cn(limited > 0 && "border-action text-action")}
        onClick={() => setLimiting(true)}
      >
        <SlidersHorizontal size={15} aria-hidden="true" />
        {t("advice.limits")}
      </Button>
      <Select
        label={t("cards.sort")}
        value={filters.sort}
        className="lg:ms-auto lg:w-52!"
        onChange={(event) => onChange({ sort: event.target.value as AdviceFilters["sort"] })}
      >
        {sorts.map((sort) => (
          <option key={sort} value={sort}>
            {t(`advice.sort_${sort}`)}
          </option>
        ))}
      </Select>
      <Dialog open={limiting} onOpenChange={setLimiting} title={t("advice.limits")}>
        <form onSubmit={apply} className="grid gap-4" autoComplete="off">
          <div className="grid grid-cols-2 items-end gap-3">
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
          </div>
          <Button type="submit">{t("advice.apply")}</Button>
        </form>
      </Dialog>
    </FilterBar>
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
  const reasons = useReasons(currency)(advice);
  const { card } = owned;
  const gain = advice.expectation?.versus_raw;
  const raw = money(result.raw_value, currency);
  const none = <span className="text-muted">–</span>;
  return (
    <tr
      className={cn(
        "relative transition-colors *:border-t *:border-line *:px-2 *:py-1.5",
        isCompared ? "bg-action-soft" : "hover:bg-raised",
      )}
    >
      <td className="w-11 p-0!">
        <label className="relative z-1 grid min-h-14 cursor-pointer place-items-center ps-2">
          <span className="sr-only">{t("compareCard", { name: card.name })}</span>
          <input
            type="checkbox"
            className="size-4"
            checked={isCompared}
            disabled={!isCompared && !canCompare}
            onChange={(event) => onCompare(event.target.checked)}
          />
        </label>
      </td>
      <th scope="row" className="text-start font-normal">
        <span className="flex items-center gap-3">
          <span className="w-8 shrink-0">
            <CardPicture item={owned} size="tiny" />
          </span>
          <span className="min-w-0">
            <Link
              href={`/cards/${owned.id}`}
              className="font-medium wrap-anywhere after:absolute after:inset-0"
            >
              <bdi>{card.name}</bdi>
            </Link>{" "}
            <bdi className="text-xs inline-block max-w-full text-muted">{card.number}</bdi>
            {copies > 1 && (
              <span className="ms-1.5 rounded-sm bg-raised px-1.5 py-0.5 text-xs font-medium">
                {t("copies", { count: copies })}
              </span>
            )}
            <span className="cut-end line-clamp-1 text-xs wrap-anywhere text-muted">
              <bdi>{[setLabel(card), printing(card)].filter(Boolean).join(" · ")}</bdi>
            </span>
            <span className="mt-1 block md:hidden">
              <Verdict category={advice.category} />
            </span>
          </span>
        </span>
      </th>
      <td className="max-w-md max-md:hidden">
        <Verdict category={advice.category} />
        <span className="mt-0.5 line-clamp-2 text-xs text-muted">{reasons[0]}</span>
      </td>
      <td className="text-end max-lg:hidden">
        {advice.score === null ? (
          none
        ) : (
          <span className="inline-grid w-16 justify-items-end gap-1">
            {advice.score}
            <Meter share={advice.score / 100} className="w-full" />
          </span>
        )}
      </td>
      <td className="text-end max-lg:hidden">{raw ? <bdi>{raw}</bdi> : none}</td>
      <td className="pe-4! text-end">
        {gain ? <Delta amount={Number(gain)} currency={currency} /> : none}
        {raw && (
          <span className="block text-xs text-muted lg:hidden">{t("raw", { amount: raw })}</span>
        )}
      </td>
    </tr>
  );
}
