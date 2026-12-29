"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight, CircleCheck, FileDown, X } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { useSearchParams } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Empty } from "@/components/ui/empty";
import { FilterBar } from "@/components/ui/filter-bar";
import { Meter } from "@/components/ui/meter";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { PageHeader } from "@/components/ui/page-header";
import { Select } from "@/components/ui/select";
import { Stat, StatStrip } from "@/components/ui/stat";
import { useToast } from "@/components/ui/toast";
import { currencies } from "@/features/cards/options";
import { cardValues, collectionList, gameList } from "@/features/cards/queries";
import { currentChoices, replaceAddress } from "@/lib/address";
import { api, unwrap } from "@/lib/api/client";
import { progress, type Saved } from "./amounts";
import {
  nextFrom,
  noFilters,
  PAGE_SIZE,
  parseFilters,
  previousFrom,
  states,
  toAddress,
  toConditions,
  type MissingFilters,
} from "./filters";
import { LatestPurchases } from "./latest";
import { PriceRow } from "./price-row";
import { missingPage, refreshOthers, reloadMissing } from "./queries";
import { TogetherDialog } from "./together-dialog";

type Change = (change: Partial<MissingFilters>) => void;

/** Every copy whose price is not known, to type prices one after another or one for many. */
export function MissingPricesView({ currency: preferred }: { currency: string }) {
  const t = useTranslations("purchases");
  const format = useFormatter();
  const toast = useToast();
  const client = useQueryClient();
  const filters = parseFilters(useSearchParams());
  const found = useQuery(missingPage(filters));
  const [currency, setCurrency] = useState(preferred);
  /** By the first copy of the line. The lines stay where they are until the list is reloaded. */
  const [saved, setSaved] = useState<ReadonlyMap<string, Saved>>(new Map());
  /** Kept while searching, because things that were bought together are often found apart. */
  const [chosen, setChosen] = useState<ReadonlySet<string>>(new Set());
  const [isTogether, setTogether] = useState(false);

  const show: Change = (change) => {
    setSaved(new Map());
    const now = parseFilters(currentChoices());
    replaceAddress(toAddress({ ...now, from: 0, ...change }), { toTop: "from" in change });
    void reloadMissing(client);
  };
  const everything = useMutation({
    mutationFn: () =>
      unwrap(
        api.GET("/api/v1/purchases/missing/ids", { params: { query: toConditions(filters) } }),
      ),
    onSuccess: (ids) => setChosen(new Set([...chosen, ...ids])),
  });
  const choose = (ids: readonly string[], isAdding: boolean) => {
    const next = new Set(chosen);
    for (const id of ids) {
      if (isAdding) next.add(id);
      else next.delete(id);
    }
    setChosen(next);
  };
  const onSaved = (ids: readonly string[], price: Saved | undefined) => {
    // Several can be on their way at once.
    setSaved((current) => {
      const next = new Map(current);
      if (price) next.set(ids[0]!, price);
      else next.delete(ids[0]!);
      return next;
    });
    if (price) setChosen((current) => new Set([...current].filter((id) => !ids.includes(id))));
  };

  const page = found.data;
  const rows = page?.items ?? [];
  const filled = rows.filter(({ ids }) => saved.has(ids[0]!));
  const known = page && progress(page, filled);
  const next = nextFrom(filters.from, rows.length, filled.length);
  const left = (page?.total ?? 0) - filled.length;
  const active = [filters.game, filters.set, filters.collection, filters.state].filter(Boolean);
  const isFiltered = active.length > 0 || filters.q !== "";
  const open = rows.filter(({ ids }) => !saved.has(ids[0]!)).flatMap(({ ids }) => ids);
  const allChosen = open.length > 0 && open.every((id) => chosen.has(id));

  return (
    <>
      <PageHeader
        title={t("title")}
        intro={t("intro")}
        actions={
          <Select
            label={t("typedIn")}
            value={currency}
            onChange={(event) => setCurrency(event.target.value)}
          >
            {currencies.map((code) => (
              <option key={code} value={code}>
                {t("typedInCurrency", { code })}
              </option>
            ))}
          </Select>
        }
      />
      {known && known.copies > 0 && (
        <StatStrip className="mb-4 grid-cols-2">
          <Stat
            label={t("knownCopies")}
            value={t("knownOf", { known: known.known, copies: known.copies })}
            note={<Meter share={known.known / known.copies} className="mt-1.5" />}
          />
          <Stat
            label={t("knownValue")}
            value={
              known.share === null
                ? t("notKnown")
                : format.number(known.share, { style: "percent", maximumFractionDigits: 0 })
            }
            note={t("knownValueNote")}
          />
        </StatStrip>
      )}
      <FilterBar
        q={filters.q}
        placeholder={t("search")}
        onSearch={(q) => show({ q })}
        active={active.length}
        onClear={() => show(noFilters)}
      >
        <Filters filters={filters} onChange={show} />
      </FilterBar>
      {found.isPending && <Skeleton className="h-96" />}
      {found.isError && <ErrorNotice error={found.error} onRetry={() => void found.refetch()} />}
      {page && page.total === 0 && (
        <Empty icon={CircleCheck} title={t(isFiltered ? "noMatch" : "allKnown")}>
          {isFiltered && (
            <Button variant="secondary" onClick={() => show(noFilters)}>
              {t("showAll")}
            </Button>
          )}
        </Empty>
      )}
      {page && page.total > 0 && rows.length === 0 && (
        <Empty icon={CircleCheck} title={t("endOfList")}>
          <Button onClick={() => show({ from: 0 })}>{t("fromStart")}</Button>
        </Empty>
      )}
      {rows.length > 0 && (
        <>
          <div className="mb-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-muted">
            <label className="inline-flex min-h-8 items-center gap-2 pointer-coarse:min-h-control">
              <input
                type="checkbox"
                className="size-4 accent-action"
                checked={allChosen}
                disabled={open.length === 0}
                onChange={() => choose(open, !allChosen)}
              />
              {t("choosePage")}
            </label>
            {allChosen && left > open.length && page!.total > rows.length && (
              <Button
                variant="quiet"
                className="px-2 text-action"
                busy={everything.isPending}
                onClick={() => everything.mutate()}
              >
                {t("chooseAll")}
              </Button>
            )}
            <p className="ms-auto max-sm:basis-full">{t("keys")}</p>
          </div>
          <ErrorNotice error={everything.error} />
          <ul className="divide-y divide-line overflow-hidden panel">
            {rows.map((row) => (
              <PriceRow
                key={row.ids[0]}
                row={row}
                valueCurrency={page!.currency}
                currency={currency}
                saved={saved.get(row.ids[0]!)}
                isChosen={row.ids.every((id) => chosen.has(id))}
                onChoose={() => choose(row.ids, !row.ids.every((id) => chosen.has(id)))}
                onSaved={(price) => onSaved(row.ids, price)}
              />
            ))}
          </ul>
          <nav aria-label={t("pages")} className="mt-4 flex items-center justify-center gap-3">
            {filters.from > 0 && (
              <Button
                variant="secondary"
                onClick={() => show({ from: previousFrom(filters.from) })}
              >
                <ChevronLeft size={16} className="rtl:-scale-x-100" aria-hidden="true" />
                {t("previous")}
              </Button>
            )}
            {next < left && (
              <Button variant="secondary" onClick={() => show({ from: next })}>
                {t("next", { count: Math.min(PAGE_SIZE, left - next) })}
                <ChevronRight size={16} className="rtl:-scale-x-100" aria-hidden="true" />
              </Button>
            )}
          </nav>
          <p className="mt-3 flex items-start gap-1.5 text-xs text-muted">
            <FileDown size={14} className="mt-0.5 shrink-0" aria-hidden="true" />
            <span>{t("fileHint")}</span>
          </p>
        </>
      )}
      {chosen.size > 0 && (
        <section
          aria-label={t("chosenLabel")}
          className="sticky bottom-3 z-20 mx-auto mt-4 flex w-fit max-w-full animate-enter flex-wrap items-center gap-2 overlay p-2 max-lg:bottom-20"
        >
          <p role="status" className="px-2 text-sm font-semibold">
            {t("chosen", { count: chosen.size })}
          </p>
          <Button onClick={() => setTogether(true)}>{t("together")}</Button>
          <Button
            variant="quiet"
            size="icon"
            aria-label={t("clearChosen")}
            onClick={() => setChosen(new Set())}
          >
            <X size={16} aria-hidden="true" />
          </Button>
        </section>
      )}
      <TogetherDialog
        open={isTogether && chosen.size > 0}
        onOpenChange={setTogether}
        ids={[...chosen]}
        currency={currency}
        onLeaveOut={(ids) => choose(ids, false)}
        onDone={(copies) => {
          setTogether(false);
          setChosen(new Set());
          toast(t("savedTogether", { count: copies }));
          show({});
          void refreshOthers(client);
        }}
      />
      <LatestPurchases onUndone={() => show({})} />
    </>
  );
}

function Filters({ filters, onChange }: { filters: MissingFilters; onChange: Change }) {
  const t = useTranslations("cards");
  const collections = useQuery(collectionList);
  const games = useQuery(gameList);
  const sets = useQuery({ ...cardValues(filters.game), enabled: filters.game !== "" }).data?.sets;
  return (
    <>
      <Select
        label={t("state")}
        value={filters.state}
        isActive={filters.state !== ""}
        onChange={(event) => onChange({ state: event.target.value as MissingFilters["state"] })}
      >
        <option value="">{t("allStates")}</option>
        {states.map((state) => (
          <option key={state} value={state}>
            {t(state)}
          </option>
        ))}
      </Select>
      <Select
        label={t("collection")}
        value={filters.collection}
        isActive={filters.collection !== ""}
        onChange={(event) => onChange({ collection: event.target.value })}
      >
        <option value="">{t("allCollections")}</option>
        {collections.data?.map(({ id, name }) => (
          <option key={id} value={id}>
            {name}
          </option>
        ))}
      </Select>
      <Select
        label={t("game")}
        value={filters.game}
        isActive={filters.game !== ""}
        onChange={(event) => onChange({ game: event.target.value, set: "" })}
      >
        <option value="">{t("allGames")}</option>
        {games.data?.map(({ slug, name }) => (
          <option key={slug} value={slug}>
            {name}
          </option>
        ))}
      </Select>
      {filters.game && (
        <Select
          label={t("set")}
          value={filters.set}
          isActive={filters.set !== ""}
          onChange={(event) => onChange({ set: event.target.value })}
        >
          <option value="">{t("any_set")}</option>
          {sets?.map(({ value }) => (
            <option key={value} value={value}>
              {value}
            </option>
          ))}
        </Select>
      )}
    </>
  );
}
