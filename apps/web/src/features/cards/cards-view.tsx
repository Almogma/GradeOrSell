"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, FileUp, HandCoins, LayoutGrid, List, Plus } from "lucide-react";
import { useTranslations } from "next-intl";
import { useSearchParams } from "next/navigation";
import { useState, type FormEvent } from "react";
import { Button, ButtonLink } from "@/components/ui/button";
import { Confirm } from "@/components/ui/confirm";
import { Dialog } from "@/components/ui/dialog";
import { SelectField, TextField } from "@/components/ui/field";
import { FilterPanel } from "@/components/ui/filter-panel";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { Pager } from "@/components/ui/pager";
import { queryOf, SavedFilters } from "@/features/saved-filters/saved-filters";
import { SellButton } from "@/features/selling/sell-dialog";
import { api, unwrap, type Card } from "@/lib/api/client";
import { replaceAddress } from "@/lib/address";
import { cn } from "@/lib/cn";
import { BulkForm } from "./bulk-form";
import { CardGrid } from "./card-grid";
import { CardList } from "./card-list";
import { useLanguageName } from "./describe";
import {
  countLimits,
  isFiltered,
  noFilters,
  PAGE_SIZE,
  parseFilters,
  costStates,
  priceStates,
  sorts,
  states,
  toAddress,
  toConditions,
  views,
  type CardFilters,
  type View,
} from "./filters";
import { languages } from "./options";
import { byRarity, rarityLabel } from "@/features/games/checklist-rules";
import { useGame } from "@/features/games/game";
import { cardPage, cardsKey, cardValues, collectionList, gameList } from "./queries";

export function CardsView({ currency }: { currency: string }) {
  const t = useTranslations("cards");
  const filters = parseFilters(useSearchParams());
  const cards = useQuery(cardPage(filters));
  const [selected, setSelected] = useState<ReadonlySet<string>>(new Set());

  const show = (change: Partial<CardFilters>) => {
    // A hidden selection could be removed by accident.
    setSelected(new Set());
    replaceAddress(toAddress({ ...filters, page: 1, ...change }), { toTop: "page" in change });
  };
  const total = cards.data?.total ?? 0;
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const isEmpty = cards.data !== undefined && total === 0 && !isFiltered(filters);

  return (
    <>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-4 sm:mb-6">
        <h1 className="label-type text-3xl">{t("title")}</h1>
        <div className="flex flex-wrap gap-2 sm:gap-3">
          {total > 0 && (
            <a
              href="/api/v1/cards/export"
              download
              className="hidden min-h-11 items-center gap-2 rounded-md px-3 text-sm font-semibold text-muted hover:bg-raised hover:text-ink sm:inline-flex"
            >
              <Download size={18} aria-hidden="true" />
              {t("export")}
            </a>
          )}
          <ButtonLink href="/sold" variant="quiet">
            <HandCoins size={18} aria-hidden="true" />
            <span className="sr-only sm:not-sr-only">{t("soldCards")}</span>
          </ButtonLink>
          <ButtonLink href="/import" variant="secondary">
            <FileUp size={18} aria-hidden="true" />
            <span className="sr-only sm:not-sr-only">{t("import")}</span>
          </ButtonLink>
          <ButtonLink href="/cards/new">
            <Plus size={18} aria-hidden="true" />
            {t("add")}
          </ButtonLink>
        </div>
      </div>

      {isEmpty ? (
        <section className="max-w-lg rounded-xl border border-line bg-surface p-8">
          <h2 className="label-type text-xl">{t("emptyTitle")}</h2>
          <p className="mt-2 text-muted">{t("emptyBody")}</p>
        </section>
      ) : (
        <>
          <SavedFilters
            list="cards"
            current={queryOf(toAddress({ ...filters, page: 1 }))}
            onOpen={(query) => show(parseFilters(new URLSearchParams(query)))}
          />
          <Filters key={filters.q} filters={filters} onChange={show} />
          {cards.isPending && <Skeleton className="h-96" />}
          {cards.isError && (
            <ErrorNotice error={cards.error} onRetry={() => void cards.refetch()} />
          )}
          {cards.data && total === 0 && (
            <div className="flex flex-wrap items-center gap-4 py-8">
              <p className="text-muted">{t("noMatch")}</p>
              <Button variant="secondary" onClick={() => show(noFilters)}>
                {t("clear")}
              </Button>
            </div>
          )}
          {cards.data && total > 0 && (
            <>
              {selected.size > 0 ? (
                <BulkActions
                  selected={selected}
                  currency={currency}
                  onDone={() => setSelected(new Set())}
                />
              ) : (
                <div className="mb-3 flex min-h-11 items-center justify-between gap-4">
                  <p className="text-sm text-muted" role="status">
                    {t("count", { count: total })}
                  </p>
                  <ViewSwitch view={filters.view} onChange={(view) => show({ view })} />
                </div>
              )}
              <Selection
                key={toAddress(filters)}
                filters={filters}
                cards={cards.data.items}
                total={total}
                selected={selected}
                onSelect={setSelected}
              />
              <Pager page={filters.page} pages={pages} onChange={(page) => show({ page })} />
            </>
          )}
        </>
      )}
    </>
  );
}

function Filters({
  filters,
  onChange,
}: {
  filters: CardFilters;
  onChange: (change: Partial<CardFilters>) => void;
}) {
  const t = useTranslations("cards");
  const collections = useQuery(collectionList);
  const games = useQuery(gameList);
  const languageName = useLanguageName();
  const search = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    onChange({ q: String(new FormData(event.currentTarget).get("q")).trim() });
  };
  return (
    <div className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-6">
      <form onSubmit={search} role="search" className="col-span-2">
        <TextField
          label={t("search")}
          name="q"
          type="search"
          defaultValue={filters.q}
          placeholder={t("searchHint")}
          maxLength={100}
          enterKeyHint="search"
        />
      </form>
      <SelectField
        label={t("sort")}
        value={filters.sort}
        onChange={(event) => onChange({ sort: event.target.value as CardFilters["sort"] })}
      >
        {sorts.map((sort) => (
          <option key={sort} value={sort}>
            {t(`sort_${sort}`)}
          </option>
        ))}
      </SelectField>
      <FilterPanel active={countLimits(filters)}>
        <SelectField
          label={t("state")}
          value={filters.state}
          onChange={(event) => onChange({ state: event.target.value as CardFilters["state"] })}
        >
          <option value="">{t("allStates")}</option>
          {states.map((state) => (
            <option key={state} value={state}>
              {t(state)}
            </option>
          ))}
        </SelectField>
        <SelectField
          label={t("collection")}
          value={filters.collection}
          onChange={(event) => onChange({ collection: event.target.value })}
        >
          <option value="">{t("allCollections")}</option>
          {collections.data?.map(({ id, name }) => (
            <option key={id} value={id}>
              {name}
            </option>
          ))}
        </SelectField>
        <SelectField
          label={t("game")}
          value={filters.game}
          onChange={(event) =>
            onChange({ game: event.target.value, set: "", rarity: "", artwork: "" })
          }
        >
          <option value="">{t("allGames")}</option>
          {games.data?.map(({ slug, name }) => (
            <option key={slug} value={slug}>
              {name}
            </option>
          ))}
        </SelectField>
        {filters.game && <GameFilters filters={filters} onChange={onChange} />}
        <SelectField
          label={t("language")}
          value={filters.language}
          onChange={(event) =>
            onChange({ language: event.target.value as CardFilters["language"] })
          }
        >
          <option value="">{t("allLanguages")}</option>
          {languages.map((code) => (
            <option key={code} value={code}>
              {languageName(code)}
            </option>
          ))}
        </SelectField>
        <>
          <SelectField
            label={t("estimate")}
            value={filters.price}
            onChange={(event) => onChange({ price: event.target.value as CardFilters["price"] })}
          >
            <option value="">{t("allStates")}</option>
            {priceStates.map((state) => (
              <option key={state} value={state}>
                {t(`price_${state}`)}
              </option>
            ))}
          </SelectField>
          <SelectField
            label={t("costState")}
            value={filters.cost}
            onChange={(event) => onChange({ cost: event.target.value as CardFilters["cost"] })}
          >
            <option value="">{t("allStates")}</option>
            {costStates.map((state) => (
              <option key={state} value={state}>
                {t(`cost_${state}`)}
              </option>
            ))}
          </SelectField>
        </>
      </FilterPanel>
    </div>
  );
}

/** Only what the cards of this game have, in the order that the game gives them. */
function GameFilters({
  filters,
  onChange,
}: {
  filters: CardFilters;
  onChange: (change: Partial<CardFilters>) => void;
}) {
  const t = useTranslations("cards");
  const game = useGame(filters.game);
  const values = useQuery(cardValues(filters.game)).data;
  const rarities = byRarity(game, values?.rarities.map(({ value }) => value) ?? []);
  const lists = [
    { name: "set", label: t("set"), values: values?.sets.map(({ value }) => value) ?? [] },
    { name: "rarity", label: t("rarity"), values: rarities },
    {
      name: "artwork",
      label: t("artwork"),
      values: values?.artworks.map(({ value }) => value) ?? [],
    },
  ] as const;
  return (
    <>
      {lists
        .filter(({ name, values }) => values.length > 1 || filters[name])
        .map(({ name, label, values }) => (
          <SelectField
            key={name}
            label={label}
            value={filters[name]}
            onChange={(event) => onChange({ [name]: event.target.value })}
          >
            <option value="">{t("anyValue")}</option>
            {filters[name] && !values.includes(filters[name]) && (
              <option value={filters[name]}>{filters[name]}</option>
            )}
            {values.map((value) => (
              <option key={value} value={value}>
                {name === "rarity"
                  ? rarityLabel(game, value)
                  : value === "Standard"
                    ? t("standard")
                    : value}
              </option>
            ))}
          </SelectField>
        ))}
    </>
  );
}

const viewIcons = { list: List, grid: LayoutGrid };

function ViewSwitch({ view, onChange }: { view: View; onChange: (view: View) => void }) {
  const t = useTranslations("cards");
  return (
    <div role="group" aria-label={t("view")} className="flex">
      {views.map((name) => {
        const Icon = viewIcons[name];
        return (
          <button
            key={name}
            type="button"
            aria-pressed={view === name}
            aria-label={t(`view_${name}`)}
            onClick={() => onChange(name)}
            className={cn(
              "grid size-11 place-items-center rounded-md",
              view === name ? "bg-raised text-ink" : "text-muted hover:text-ink",
            )}
          >
            <Icon size={19} aria-hidden="true" />
          </button>
        );
      })}
    </div>
  );
}

/** The API changes this many at once. */
const MOST_AT_ONCE = 500;

/** The cards as rows or pictures, and which of them are chosen. */
function Selection({
  filters,
  cards,
  total,
  selected,
  onSelect,
}: {
  filters: CardFilters;
  cards: Card[];
  total: number;
  selected: ReadonlySet<string>;
  onSelect: (ids: ReadonlySet<string>) => void;
}) {
  const t = useTranslations("cards");
  const everything = useMutation({
    mutationFn: () =>
      unwrap(api.GET("/api/v1/cards/ids", { params: { query: toConditions(filters) } })),
    onSuccess: (ids) => onSelect(new Set(ids)),
  });
  /** All of them, or none when all were chosen. */
  const toggle = (...ids: string[]) => {
    const isAdding = ids.some((id) => !selected.has(id));
    const next = new Set(selected);
    for (const id of ids) {
      if (isAdding) next.add(id);
      else next.delete(id);
    }
    onSelect(next);
  };
  const allSelected = cards.every((card) => selected.has(card.id));
  const canSelectMore =
    allSelected && total > cards.length && selected.size < Math.min(total, MOST_AT_ONCE);
  return (
    <>
      <div className="mb-3 flex flex-wrap items-center gap-x-4 rounded-xl border border-line bg-raised px-4 text-sm text-muted">
        <label className="flex min-h-11 items-center gap-3">
          <input
            type="checkbox"
            className="size-5 accent-action"
            checked={allSelected}
            onChange={() => onSelect(new Set(allSelected ? [] : cards.map((card) => card.id)))}
          />
          {t("selectAll")}
        </label>
        {canSelectMore && (
          <Button variant="quiet" busy={everything.isPending} onClick={() => everything.mutate()}>
            {total > MOST_AT_ONCE
              ? t("selectMost", { count: MOST_AT_ONCE })
              : t("selectEvery", { count: total })}
          </Button>
        )}
        <ErrorNotice error={everything.error} />
      </div>
      {filters.view === "grid" ? (
        <CardGrid cards={cards} selected={selected} onToggle={toggle} />
      ) : (
        <CardList cards={cards} selected={selected} onToggle={toggle} />
      )}
    </>
  );
}

function BulkActions({
  selected,
  currency,
  onDone,
}: {
  selected: ReadonlySet<string>;
  currency: string;
  onDone: () => void;
}) {
  const t = useTranslations("cards");
  const client = useQueryClient();
  const collections = useQuery(collectionList);
  const [target, setTarget] = useState("");
  const [confirming, setConfirming] = useState(false);
  const [editing, setEditing] = useState(false);
  const ids = [...selected];
  const onSuccess = async () => {
    await client.invalidateQueries({ queryKey: cardsKey });
    onDone();
  };
  const move = useMutation({
    mutationFn: (collection_id: string) =>
      unwrap(api.POST("/api/v1/cards/move", { body: { ids, collection_id } })),
    onSuccess,
  });
  const remove = useMutation({
    mutationFn: () => unwrap(api.POST("/api/v1/cards/remove", { body: { ids } })),
    onSuccess,
  });
  return (
    <div className="mb-3 flex flex-wrap items-center gap-3">
      <p role="status" className="text-sm font-semibold">
        {t("selected", { count: selected.size })}
      </p>
      <select
        aria-label={t("moveTo")}
        value={target}
        onChange={(event) => setTarget(event.target.value)}
        className="min-h-11 max-w-56 rounded-md border border-control bg-surface px-3 text-ink"
      >
        <option value="">{t("moveTo")}</option>
        {collections.data?.map(({ id, name }) => (
          <option key={id} value={id}>
            {name}
          </option>
        ))}
      </select>
      <Button
        variant="secondary"
        disabled={!target}
        busy={move.isPending}
        onClick={() => move.mutate(target)}
      >
        {t("move")}
      </Button>
      <Button variant="secondary" onClick={() => setEditing(true)}>
        {t("bulkEdit")}
      </Button>
      <Dialog
        open={editing}
        onOpenChange={setEditing}
        title={t("bulkTitle", { count: selected.size })}
      >
        <BulkForm ids={ids} onDone={onSuccess} />
      </Dialog>
      <SellButton ids={ids} currency={currency} onSold={onDone} />
      <Button variant="danger" onClick={() => setConfirming(true)}>
        {t("remove")}
      </Button>
      <ErrorNotice error={move.error} />
      <Confirm
        open={confirming}
        onClose={() => setConfirming(false)}
        title={t("removeQuestion", { count: selected.size })}
        body={t("removeBody")}
        action={t("remove")}
        onConfirm={() => remove.mutate()}
        busy={remove.isPending}
        error={remove.error}
      />
    </div>
  );
}
