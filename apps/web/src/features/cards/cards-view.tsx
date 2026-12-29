"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Download,
  FileUp,
  FolderInput,
  LayoutGrid,
  Plus,
  SearchX,
  SquarePen,
  Trash2,
  X,
} from "lucide-react";
import { useTranslations } from "next-intl";
import { useSearchParams } from "next/navigation";
import { useState, type ReactNode } from "react";
import { Button, ButtonLink } from "@/components/ui/button";
import { Confirm } from "@/components/ui/confirm";
import { Dialog } from "@/components/ui/dialog";
import { Empty } from "@/components/ui/empty";
import { FilterBar } from "@/components/ui/filter-bar";
import { Menu, MenuItem } from "@/components/ui/menu";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { PageHeader } from "@/components/ui/page-header";
import { Pager } from "@/components/ui/pager";
import { Select } from "@/components/ui/select";
import { useToast } from "@/components/ui/toast";
import { byRarity, rarityLabel } from "@/features/games/checklist-rules";
import { useGame } from "@/features/games/game";
import { pricesOfCards } from "@/features/graded-sales/queries";
import { Attribution } from "@/features/graded-sales/sources";
import { queryOf, SavedFilters } from "@/features/saved-filters/saved-filters";
import { SellButton } from "@/features/selling/sell-dialog";
import { currentChoices, replaceAddress } from "@/lib/address";
import { api, unwrap, type Card } from "@/lib/api/client";
import { BulkForm } from "./bulk-form";
import { CardGrid } from "./card-grid";
import { CardTable } from "./card-table";
import { useLanguageName } from "./describe";
import {
  costStates,
  countLimits,
  gradesInUse,
  isFiltered,
  noFilters,
  PAGE_SIZE,
  parseFilters,
  priceStates,
  sorts,
  states,
  toAddress,
  toConditions,
  type CardFilters,
} from "./filters";
import { languages } from "./options";
import { ViewSwitch } from "./view-switch";
import { ProfitFilter } from "./profit-filter";
import { cardPage, cardsKey, cardValues, collectionList, gameList } from "./queries";

type Change = (change: Partial<CardFilters>) => void;

/** Every item that is owned: found, narrowed down, and changed many at a time. */
export function CardsView({ currency }: { currency: string }) {
  const t = useTranslations("cards");
  const filters = parseFilters(useSearchParams());
  const cards = useQuery(cardPage(filters));
  const [selected, setSelected] = useState<ReadonlySet<string>>(new Set());

  const show: Change = (change) => {
    // A hidden selection could be removed by accident.
    setSelected(new Set());
    const now = parseFilters(currentChoices());
    replaceAddress(toAddress({ ...now, page: 1, ...change }), { toTop: "page" in change });
  };
  // The view and the order are how somebody works, not what they look for.
  const clear = () => show({ ...noFilters, view: filters.view, sort: filters.sort });
  const total = cards.data?.total ?? 0;
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const isEmpty = cards.data !== undefined && total === 0 && !isFiltered(filters);

  return (
    <>
      <PageHeader
        title={t("title")}
        actions={
          <>
            {total > 0 && (
              <a
                href="/api/v1/cards/export"
                download
                className="hidden min-h-control items-center gap-1.5 rounded-md px-3 text-sm font-medium text-muted hover:bg-raised hover:text-ink sm:inline-flex"
              >
                <Download size={16} aria-hidden="true" />
                {t("export")}
              </a>
            )}
            <ButtonLink href="/import" variant="secondary">
              <FileUp size={16} aria-hidden="true" />
              {t("import")}
            </ButtonLink>
            <ButtonLink href="/cards/new" variant="secondary">
              <Plus size={16} aria-hidden="true" />
              {t("add")}
            </ButtonLink>
          </>
        }
      />
      {isEmpty ? (
        <Empty icon={LayoutGrid} title={t("emptyTitle")}>
          <p className="basis-full">{t("emptyBody")}</p>
          <ButtonLink href="/import">{t("import")}</ButtonLink>
          <ButtonLink href="/cards/new" variant="secondary">
            {t("add")}
          </ButtonLink>
        </Empty>
      ) : (
        <>
          <FilterBar
            q={filters.q}
            placeholder={t("searchHint")}
            onSearch={(q) => show({ q })}
            active={countLimits(filters)}
            onClear={clear}
          >
            <Filters filters={filters} onChange={show} />
          </FilterBar>
          <div className="mb-3 flex flex-wrap items-center gap-x-3 gap-y-2">
            <p className="text-sm text-muted" role="status">
              {cards.data && t("count", { count: total })}
            </p>
            <SavedFilters
              list="cards"
              current={queryOf(toAddress({ ...filters, page: 1 }))}
              onOpen={(query) => show(parseFilters(new URLSearchParams(query)))}
            />
            <div className="ms-auto flex items-center gap-2 max-sm:w-full max-sm:justify-between">
              <Select
                label={t("sort")}
                value={filters.sort}
                onChange={(event) => show({ sort: event.target.value as CardFilters["sort"] })}
              >
                {sorts.map((sort) => (
                  <option key={sort} value={sort}>
                    {t(`sort_${sort}`)}
                  </option>
                ))}
              </Select>
              <ViewSwitch view={filters.view} onChange={(view) => show({ view })} />
            </div>
          </div>
          {Boolean(cards.data?.unsure) && (
            <p className="mb-3 text-sm text-muted">
              {t(filters.unsure ? "unsureShown" : "unsureHidden", {
                count: cards.data?.unsure ?? 0,
              })}{" "}
              <button
                type="button"
                className="inline-flex min-h-6 items-center font-medium text-action hover:underline pointer-coarse:min-h-control"
                onClick={() => show({ unsure: filters.unsure ? "" : "yes" })}
              >
                {t(filters.unsure ? "unsureHide" : "unsureShow")}
              </button>
            </p>
          )}
          {cards.isPending && <Skeleton className="h-[36rem]" />}
          {cards.isError && (
            <ErrorNotice error={cards.error} onRetry={() => void cards.refetch()} />
          )}
          {cards.data && total === 0 && (
            <Empty icon={SearchX} title={t("noMatch")}>
              {(filters.nine || filters.ten) && <p className="basis-full">{t("profitNoMatch")}</p>}
              {filters.nine && (
                <Button onClick={() => show({ nine: "", ten: filters.ten || filters.nine })}>
                  {t("profitOnlyTen")}
                </Button>
              )}
              <Button variant="secondary" onClick={clear}>
                {t("clear")}
              </Button>
            </Empty>
          )}
          {cards.data && total > 0 && (
            <>
              <Selection
                key={toAddress(filters)}
                filters={filters}
                cards={cards.data.items}
                total={total}
                selected={selected}
                onSelect={setSelected}
              />
              <Pager page={filters.page} pages={pages} onChange={(page) => show({ page })} />
              {selected.size > 0 && (
                <BulkActions
                  selected={selected}
                  currency={currency}
                  onDone={() => setSelected(new Set())}
                />
              )}
            </>
          )}
        </>
      )}
    </>
  );
}

function Filters({ filters, onChange }: { filters: CardFilters; onChange: Change }) {
  const t = useTranslations("cards");
  const collections = useQuery(collectionList);
  const games = useQuery(gameList);
  const languageName = useLanguageName();
  /** What every list here has in common. The first option leaves nothing out. */
  const list = <Name extends keyof CardFilters>(name: Name, label: string, all: string) => ({
    label,
    value: filters[name] as string,
    isActive: filters[name] !== "",
    all: <option value="">{all}</option>,
  });
  const field = (
    { all, ...props }: ReturnType<typeof list>,
    change: (value: string) => Partial<CardFilters>,
    options: ReactNode,
  ) => (
    <Select {...props} onChange={(event) => onChange(change(event.target.value))}>
      {all}
      {options}
    </Select>
  );
  return (
    <>
      {field(
        list("state", t("state"), t("allStates")),
        (value) => ({ state: value as CardFilters["state"] }),
        states.map((state) => (
          <option key={state} value={state}>
            {t(state)}
          </option>
        )),
      )}
      {field(
        list("collection", t("collection"), t("allCollections")),
        (collection) => ({ collection }),
        collections.data?.map(({ id, name }) => (
          <option key={id} value={id}>
            {name}
          </option>
        )),
      )}
      {field(
        list("game", t("game"), t("allGames")),
        (game) => ({ game, set: "", rarity: "", artwork: "" }),
        games.data?.map(({ slug, name }) => (
          <option key={slug} value={slug}>
            {name}
          </option>
        )),
      )}
      {filters.game && <GameFilters filters={filters} onChange={onChange} />}
      {field(
        list("language", t("language"), t("allLanguages")),
        (value) => ({ language: value as CardFilters["language"] }),
        languages.map((code) => (
          <option key={code} value={code}>
            {languageName(code)}
          </option>
        )),
      )}
      {field(
        list("price", t("estimate"), t("anyPrice")),
        (value) => ({ price: value as CardFilters["price"] }),
        priceStates.map((state) => (
          <option key={state} value={state}>
            {t(`price_${state}`)}
          </option>
        )),
      )}
      {field(
        list("cost", t("costState"), t("anyCost")),
        (value) => ({ cost: value as CardFilters["cost"] }),
        costStates.map((state) => (
          <option key={state} value={state}>
            {t(`cost_${state}`)}
          </option>
        )),
      )}
      <ProfitFilter nine={filters.nine} ten={filters.ten} onChange={onChange} />
    </>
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
          <Select
            key={name}
            label={label}
            isActive={filters[name] !== ""}
            value={filters[name]}
            onChange={(event) => onChange({ [name]: event.target.value })}
          >
            <option value="">{t(`any_${name}`)}</option>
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
          </Select>
        ))}
    </>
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
  const gradable = cards.filter(
    ({ card, copy_info: copy }) => card.kind !== "sealed" && !copy.grading_company,
  );
  const prices = useQuery(pricesOfCards(gradable.map(({ id }) => id))).data;
  const everything = useMutation({
    mutationFn: () =>
      unwrap(api.GET("/api/v1/cards/ids", { params: { query: toConditions(filters) } })),
    onSuccess: (ids) => onSelect(new Set(ids)),
  });
  /** All of them, or none when all were chosen. */
  const onToggle = (...ids: string[]) => {
    const isAdding = ids.some((id) => !selected.has(id));
    const next = new Set(selected);
    for (const id of ids) {
      if (isAdding) next.add(id);
      else next.delete(id);
    }
    onSelect(next);
  };
  const chosen = cards.filter(({ id }) => selected.has(id)).length;
  const allSelected = chosen === cards.length;
  const canSelectMore =
    allSelected && total > cards.length && selected.size < Math.min(total, MOST_AT_ONCE);
  const box = (
    <input
      type="checkbox"
      className="size-4 accent-action"
      checked={allSelected}
      ref={(element) => {
        if (element) element.indeterminate = chosen > 0 && !allSelected;
      }}
      onChange={() => onSelect(new Set(allSelected ? [] : cards.map((card) => card.id)))}
    />
  );
  const list = { cards, prices, selected, onToggle };
  return (
    <>
      {canSelectMore && (
        <p className="mb-3 flex items-center justify-center gap-1 rounded-lg bg-raised px-3 py-1 text-sm">
          {t("pageSelected", { count: cards.length })}
          <Button
            variant="quiet"
            className="text-action"
            busy={everything.isPending}
            onClick={() => everything.mutate()}
          >
            {total > MOST_AT_ONCE
              ? t("selectMost", { count: MOST_AT_ONCE })
              : t("selectEvery", { count: total })}
          </Button>
        </p>
      )}
      <ErrorNotice error={everything.error} />
      {filters.view === "grid" ? (
        <>
          <label className="mb-2 inline-flex min-h-8 items-center gap-2 text-sm text-muted">
            {box}
            {t("selectAll")}
          </label>
          <CardGrid {...list} />
        </>
      ) : (
        <CardTable
          {...list}
          grades={gradesInUse(filters)}
          selectAll={
            <label className="grid place-items-center">
              <span className="sr-only">{t("selectAll")}</span>
              {box}
            </label>
          }
        />
      )}
      <Attribution
        keys={[...(prices?.values() ?? [])].flatMap((item) =>
          item.prices.map(({ source }) => source),
        )}
      />
    </>
  );
}

/** What can be done with everything that is chosen. It stays in sight while the list scrolls. */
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
  const toast = useToast();
  const client = useQueryClient();
  const collections = useQuery(collectionList);
  const [confirming, setConfirming] = useState(false);
  const [editing, setEditing] = useState(false);
  const ids = [...selected];
  const count = ids.length;
  const finish = async (message: string) => {
    await client.invalidateQueries({ queryKey: cardsKey });
    toast(message);
    onDone();
  };
  const move = useMutation({
    mutationFn: ({ id }: { id: string; name: string }) =>
      unwrap(api.POST("/api/v1/cards/move", { body: { ids, collection_id: id } })),
    onSuccess: (_, { name }) => finish(t("moved", { count, name })),
  });
  const remove = useMutation({
    mutationFn: () => unwrap(api.POST("/api/v1/cards/remove", { body: { ids } })),
    onSuccess: () => finish(t("removed", { count })),
  });
  return (
    <section
      aria-label={t("bulk")}
      className="sticky bottom-3 z-20 mx-auto mt-4 flex w-fit max-w-full animate-enter flex-wrap items-center gap-2 overlay p-2 max-lg:bottom-20"
    >
      <p role="status" className="px-2 text-sm font-semibold">
        {t("selected", { count })}
      </p>
      <Menu
        side="top"
        align="start"
        trigger={
          <Button variant="secondary" busy={move.isPending}>
            <FolderInput size={16} aria-hidden="true" />
            {t("moveTo")}
          </Button>
        }
      >
        {collections.data?.map(({ id, name }) => (
          <MenuItem key={id} onSelect={() => move.mutate({ id, name })}>
            <bdi>{name}</bdi>
          </MenuItem>
        ))}
      </Menu>
      <Button variant="secondary" onClick={() => setEditing(true)}>
        <SquarePen size={15} aria-hidden="true" />
        {t("bulkEdit")}
      </Button>
      <SellButton ids={ids} currency={currency} onSold={onDone} />
      <Button variant="danger" onClick={() => setConfirming(true)}>
        <Trash2 size={15} aria-hidden="true" />
        {t("remove")}
      </Button>
      <Button variant="quiet" size="icon" aria-label={t("clearSelection")} onClick={onDone}>
        <X size={16} aria-hidden="true" />
      </Button>
      <ErrorNotice error={move.error} />
      <Dialog open={editing} onOpenChange={setEditing} title={t("bulkTitle", { count })}>
        <BulkForm ids={ids} onDone={() => finish(t("changed", { count }))} />
      </Dialog>
      <Confirm
        open={confirming}
        onClose={() => setConfirming(false)}
        title={t("removeQuestion", { count })}
        body={t("removeBody")}
        action={t("remove")}
        onConfirm={() => remove.mutate()}
        busy={remove.isPending}
        error={remove.error}
      />
    </section>
  );
}
